import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch

os.environ["DATABASE_URL"] = "sqlite:////tmp/copypilot-test.db"

from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine
from app.main import app
from app.models.models import Event, Follower, Position, Trader, TraderScore, User
from app.services.copy_engine import copy_engine


class BackendReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    def test_simulate_copy_returns_safe_defaults(self):
        response = self.client.get(
            "/api/v1/simulate",
            params={
                "follower_equity": 1000,
                "whale_position_size": 5000,
                "whale_leverage": 10,
                "allocation_pct": 0.2,
                "risk_mode": "safe",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["risk_mode"], "safe")
        self.assertEqual(payload["result"]["leverage"], 3.0)
        self.assertLessEqual(payload["result"]["size"], 100.0)

    def test_follow_route_accepts_json_payloads(self):
        user_response = self.client.post(
            "/api/v1/users",
            json={"address": "0xuser", "equity": 2500, "risk_mode": "balanced"},
        )
        trader_response = self.client.post(
            "/api/v1/traders",
            json={"address": "0xtrader", "name": "Alpha"},
        )
        self.assertEqual(user_response.status_code, 200)
        self.assertEqual(trader_response.status_code, 200)

        follow_response = self.client.post(
            "/api/v1/follow",
            json={
                "user_address": "0xuser",
                "trader_id": trader_response.json()["trader"]["id"],
                "allocation_pct": 0.15,
                "max_leverage": 2,
                "max_position_pct": 0.08,
                "risk_mode": "safe",
            },
        )

        self.assertEqual(follow_response.status_code, 200)
        self.assertEqual(
            follow_response.json()["following"]["max_position_pct"],
            0.08,
        )
        self.assertEqual(follow_response.json()["following"]["risk_mode"], "safe")

    def test_copy_engine_honors_follow_settings_and_persists_tp_sl(self):
        db = SessionLocal()
        try:
            user = User(
                address="0xcopy-user",
                equity=1000,
                risk_mode="balanced",
                max_leverage=5.0,
                max_position_pct=0.2,
                max_daily_loss_pct=0.05,
                auto_tp_sl=True,
            )
            trader = Trader(address="0xwhale", name="Whale", total_pnl=1500)
            db.add_all([user, trader])
            db.commit()
            db.refresh(user)
            db.refresh(trader)

            follower = Follower(
                user_id=user.id,
                trader_id=trader.id,
                allocation_pct=0.1,
                max_leverage=2.0,
                max_position_pct=0.05,
                risk_mode="safe",
                is_active=True,
            )
            trader_score = TraderScore(
                trader_id=trader.id,
                total_score=85.0,
                risk_level="low",
                trading_style="swing trader",
            )
            db.add_all([follower, trader_score])
            db.commit()
            db.refresh(trader)

            with patch(
                "app.services.copy_engine.pacifica_client.create_order_with_tp_sl",
                new=AsyncMock(return_value={"order_id": "ord_123"}),
            ):
                result = asyncio.run(
                    copy_engine.process_whale_trade(
                        db,
                        trader,
                        {
                            "symbol": "BTC-PERP",
                            "side": "long",
                            "size": 10000,
                            "leverage": 8,
                            "entry_price": 50000,
                            "trader_equity": 100000,
                        },
                    )
                )

            self.assertEqual(result["results"][0]["status"], "copied")

            self.assertGreaterEqual(db.query(Event).count(), 1)

            copied_position = db.query(Position).first()
            self.assertIsNotNone(copied_position)
            self.assertAlmostEqual(copied_position.size, 30.0)
            self.assertEqual(copied_position.leverage, 2.0)
            self.assertEqual(copied_position.stop_loss, 49000.0)
            self.assertEqual(copied_position.take_profit, 53000.0)
        finally:
            db.close()

    def test_log_event_persists_event_metadata(self):
        db = SessionLocal()
        try:
            user = User(
                address="0xevent-user",
                equity=500,
                risk_mode="safe",
                max_leverage=3.0,
                max_position_pct=0.1,
                max_daily_loss_pct=0.03,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

            asyncio.run(
                copy_engine._log_event(
                    db,
                    user.id,
                    "test_event",
                    "Stored metadata",
                    metadata='{"source":"unit"}',
                )
            )
            db.commit()

            event = db.query(Event).first()
            self.assertIsNotNone(event)
            self.assertEqual(event.event_metadata, '{"source":"unit"}')
        finally:
            db.close()

    def test_demo_seed_endpoint_populates_traders_and_user(self):
        response = self.client.post(
            "/api/v1/demo/seed",
            json={"user_address": "0xdemo-seed-user", "create_user": True},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["message"], "Demo data ready")
        self.assertEqual(len(payload["traders"]), 3)
        self.assertEqual(payload["user"]["address"], "0xdemo-seed-user")

    def test_demo_trade_and_price_update_flow(self):
        seed_response = self.client.post(
            "/api/v1/demo/seed",
            json={"user_address": "0xdemo-flow-user", "create_user": True},
        )
        self.assertEqual(seed_response.status_code, 200)

        trader_id = seed_response.json()["traders"][0]["id"]

        follow_response = self.client.post(
            "/api/v1/follow",
            json={
                "user_address": "0xdemo-flow-user",
                "trader_id": trader_id,
                "allocation_pct": 0.2,
                "max_leverage": 3,
                "max_position_pct": 0.1,
                "risk_mode": "balanced",
            },
        )
        self.assertEqual(follow_response.status_code, 200)

        with patch(
            "app.services.copy_engine.pacifica_client.create_order_with_tp_sl",
            new=AsyncMock(return_value={"order_id": "demo_order_1"}),
        ):
            trade_response = self.client.post(
                "/api/v1/demo/trade",
                json={
                    "trader_id": trader_id,
                    "symbol": "BTC-PERP",
                    "side": "long",
                    "size": 10000,
                    "leverage": 8,
                    "entry_price": 50000,
                    "trader_equity": 100000,
                },
            )

        self.assertEqual(trade_response.status_code, 200)
        self.assertEqual(
            trade_response.json()["result"]["results"][0]["status"],
            "copied",
        )

        with patch(
            "app.services.copy_engine.pacifica_client.close_position",
            new=AsyncMock(return_value={"status": "closed"}),
        ):
            price_response = self.client.post(
                "/api/v1/demo/price",
                json={
                    "user_address": "0xdemo-flow-user",
                    "symbol": "BTC-PERP",
                    "current_price": 55000,
                },
            )

        self.assertEqual(price_response.status_code, 200)
        self.assertGreaterEqual(len(price_response.json()["updates"]), 1)
        self.assertEqual(len(price_response.json()["positions"]), 0)

    def test_demo_bootstrap_creates_ready_workspace_without_duplicate_positions(self):
        bootstrap_response = self.client.post(
            "/api/v1/demo/bootstrap",
            json={
                "user_address": "0xdemo-bootstrap-user",
                "create_user": True,
                "allocation_pct": 0.2,
                "max_leverage": 3,
                "max_position_pct": 0.1,
                "risk_mode": "balanced",
                "create_trade": True,
            },
        )

        self.assertEqual(bootstrap_response.status_code, 200)
        payload = bootstrap_response.json()

        self.assertEqual(payload["message"], "Demo workspace ready")
        self.assertEqual(payload["user"]["address"], "0xdemo-bootstrap-user")
        self.assertEqual(len(payload["following"]), 1)
        self.assertEqual(len(payload["positions"]), 1)
        self.assertEqual(payload["positions"][0]["status"], "open")
        self.assertIsNotNone(payload["trade_result"])

        second_bootstrap_response = self.client.post(
            "/api/v1/demo/bootstrap",
            json={
                "user_address": "0xdemo-bootstrap-user",
                "create_user": True,
                "allocation_pct": 0.2,
                "max_leverage": 3,
                "max_position_pct": 0.1,
                "risk_mode": "balanced",
                "create_trade": True,
            },
        )

        self.assertEqual(second_bootstrap_response.status_code, 200)
        second_payload = second_bootstrap_response.json()

        self.assertEqual(len(second_payload["positions"]), 1)
        self.assertIsNone(second_payload["trade_result"])


if __name__ == "__main__":
    unittest.main()
