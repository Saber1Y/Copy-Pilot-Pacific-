from datetime import datetime, timedelta
from typing import Any, Optional
from unittest.mock import AsyncMock, patch

from sqlalchemy.orm import Session

from app.models.models import Position, Trader, TraderScore, User
from app.services.copy_engine import copy_engine
from app.services.risk_engine import risk_engine
from app.services.scoring import trader_scoring


class DemoService:
    def get_demo_traders(self) -> list[dict[str, Any]]:
        now = datetime.utcnow()
        return [
            {
                "address": "0xatlas-whale",
                "name": "Atlas Whale",
                "total_trades": 142,
                "win_rate": 68.5,
                "total_pnl": 48250.0,
                "max_drawdown": 8.2,
                "avg_leverage": 3.4,
                "consistency_score": 84.0,
                "last_active": now - timedelta(hours=4),
            },
            {
                "address": "0xnova-trend",
                "name": "Nova Trend",
                "total_trades": 96,
                "win_rate": 63.1,
                "total_pnl": 32780.0,
                "max_drawdown": 11.4,
                "avg_leverage": 4.8,
                "consistency_score": 76.0,
                "last_active": now - timedelta(hours=9),
            },
            {
                "address": "0xrift-scalp",
                "name": "Rift Scalp",
                "total_trades": 214,
                "win_rate": 57.2,
                "total_pnl": 22640.0,
                "max_drawdown": 17.9,
                "avg_leverage": 7.1,
                "consistency_score": 69.0,
                "last_active": now - timedelta(hours=2),
            },
        ]

    def seed_demo_data(
        self, db: Session, user_address: Optional[str] = None, create_user: bool = True
    ) -> dict[str, Any]:
        traders: list[Trader] = []

        for payload in self.get_demo_traders():
            trader = db.query(Trader).filter(Trader.address == payload["address"]).first()

            if trader is None:
                trader = Trader(address=payload["address"], name=payload["name"])
                db.add(trader)

            trader.name = payload["name"]
            trader.total_trades = payload["total_trades"]
            trader.win_rate = payload["win_rate"]
            trader.total_pnl = payload["total_pnl"]
            trader.max_drawdown = payload["max_drawdown"]
            trader.avg_leverage = payload["avg_leverage"]
            trader.consistency_score = payload["consistency_score"]
            trader.last_active = payload["last_active"]

            traders.append(trader)

        db.commit()

        scores: dict[int, TraderScore] = {}
        for trader in traders:
            scores[trader.id] = self.ensure_trader_score(db, trader)

        user = None
        if create_user and user_address:
            user = db.query(User).filter(User.address == user_address).first()
            if user is None:
                user = User(
                    address=user_address,
                    equity=2500.0,
                    risk_mode="balanced",
                    max_leverage=risk_engine.resolve_max_leverage("balanced"),
                    max_position_pct=risk_engine.resolve_max_position_pct("balanced"),
                    max_daily_loss_pct=risk_engine.resolve_max_daily_loss_pct(
                        "balanced"
                    ),
                    auto_tp_sl=True,
                )
                db.add(user)
                db.commit()
                db.refresh(user)

        return {"traders": traders, "scores": scores, "user": user}

    def ensure_trader_score(self, db: Session, trader: Trader) -> TraderScore:
        scores = trader_scoring.calculate_trader_score(trader)
        trader_score = TraderScore(
            trader_id=trader.id,
            profitability=scores["profitability"],
            consistency=scores["consistency"],
            drawdown_control=scores["drawdown_control"],
            leverage_discipline=scores["leverage_discipline"],
            activity_freshness=scores["activity_freshness"],
            total_score=scores["total_score"],
            risk_level=scores["risk_level"],
            trading_style=scores["trading_style"],
        )
        db.add(trader_score)
        db.commit()
        db.refresh(trader_score)
        return trader_score

    async def process_demo_trade(
        self, db: Session, trader: Trader, trade_data: dict[str, Any]
    ) -> dict[str, Any]:
        with patch(
            "app.services.copy_engine.pacifica_client.create_order_with_tp_sl",
            new=AsyncMock(
                return_value={
                    "order_id": f"demo-order-{int(datetime.utcnow().timestamp())}"
                }
            ),
        ):
            return await copy_engine.process_whale_trade(db, trader, trade_data)

    async def update_market_price(
        self,
        db: Session,
        user: User,
        current_price: float,
        symbol: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        query = db.query(Position).filter(
            Position.user_id == user.id,
            Position.status == "open",
        )

        if symbol:
            query = query.filter(Position.symbol == symbol)

        positions = query.all()
        updates: list[dict[str, Any]] = []

        with patch(
            "app.services.copy_engine.pacifica_client.close_position",
            new=AsyncMock(return_value={"status": "closed"}),
        ):
            for position in positions:
                updates.append(
                    await copy_engine.manage_copied_position(db, position, current_price)
                )

        return updates


demo_service = DemoService()
