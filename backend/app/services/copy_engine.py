from typing import Any, Dict, Optional

from sqlalchemy.orm import Session
from datetime import datetime

from app.models.models import Event, Follower, Position, Trader, TraderScore, User
from app.services.pacifica import pacifica_client
from app.services.risk_engine import risk_engine


class CopyEngine:
    async def process_whale_trade(
        self, db: Session, trader: Trader, trade_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        followers = (
            db.query(Follower)
            .filter(Follower.trader_id == trader.id, Follower.is_active == True)
            .all()
        )

        trader_score = (
            db.query(TraderScore)
            .filter(TraderScore.trader_id == trader.id)
            .order_by(TraderScore.calculated_at.desc())
            .first()
        )

        results = []

        for follower_rel in followers:
            user = follower_rel.user
            follow_risk_mode = follower_rel.risk_mode or user.risk_mode

            can_copy = risk_engine.should_copy_trade(
                follower=user,
                trader=trader,
                trader_score=trader_score,
                risk_mode=follow_risk_mode,
            )

            if not can_copy["should_copy"]:
                await self._log_event(
                    db,
                    user.id,
                    "trade_skipped",
                    f"Skipped copying {trader.name}: {', '.join(can_copy['reasons'])}",
                )
                results.append(
                    {
                        "user_id": user.id,
                        "status": "skipped",
                        "reasons": can_copy["reasons"],
                    }
                )
                continue

            position_params = risk_engine.calculate_position_size(
                follower=user,
                trader_position_size=trade_data.get("size", 0),
                trader_equity=self._resolve_trader_equity(trader, trade_data),
                whale_leverage=trade_data.get("leverage", 1),
                allocation_pct=follower_rel.allocation_pct,
                risk_mode=follow_risk_mode,
                max_position_pct=follower_rel.max_position_pct,
                max_leverage=follower_rel.max_leverage,
            )

            try:
                executed_order = await self._execute_copy_trade(
                    user=user,
                    follower_rel=follower_rel,
                    trader=trader,
                    trade_data=trade_data,
                    position_params=position_params,
                )

                position = Position(
                    user_id=user.id,
                    symbol=trade_data.get("symbol", ""),
                    side=trade_data.get("side", ""),
                    size=position_params["size"],
                    entry_price=executed_order.get("entry_price", 0),
                    current_price=executed_order.get("entry_price", 0),
                    leverage=position_params["leverage"],
                    copied_from_trader_id=trader.id,
                    original_size=position_params["original_size"],
                    original_leverage=position_params["original_leverage"],
                    stop_loss=executed_order.get("stop_loss"),
                    take_profit=executed_order.get("take_profit"),
                    status="open",
                )
                db.add(position)

                await self._log_event(
                    db,
                    user.id,
                    "trade_copied",
                    f"Copied {trader.name}'s {trade_data.get('side', '')} {trade_data.get('symbol', '')} "
                    f"with {position_params['leverage']}x leverage (original: {position_params['original_leverage']}x). "
                    f"Size: ${position_params['size']:.2f} (original: ${position_params['original_size']:.2f})",
                )

                results.append(
                    {
                        "user_id": user.id,
                        "status": "copied",
                        "position_params": position_params,
                    }
                )

            except Exception as e:
                await self._log_event(
                    db,
                    user.id,
                    "trade_failed",
                    f"Failed to copy {trader.name}: {str(e)}",
                )
                results.append(
                    {"user_id": user.id, "status": "failed", "error": str(e)}
                )

        db.commit()
        return {"trader_id": trader.id, "results": results}

    async def _execute_copy_trade(
        self,
        user: User,
        follower_rel: Follower,
        trader: Trader,
        trade_data: Dict[str, Any],
        position_params: Dict[str, Any],
    ) -> Dict[str, Any]:
        stop_loss = None
        take_profit = None
        execution_risk_mode = follower_rel.risk_mode or user.risk_mode

        if user.auto_tp_sl:
            entry_price = trade_data.get("entry_price", 0)
            stop_loss = risk_engine.calculate_stop_loss(
                entry_price=entry_price,
                side=trade_data.get("side", "long"),
                risk_mode=execution_risk_mode,
            )
            take_profit = risk_engine.calculate_take_profit(
                entry_price=entry_price,
                side=trade_data.get("side", "long"),
                risk_mode=execution_risk_mode,
            )

        order_result = await pacifica_client.create_order_with_tp_sl(
            account_address=user.address,
            symbol=trade_data.get("symbol", ""),
            side=trade_data.get("side", ""),
            size=position_params["size"],
            leverage=position_params["leverage"],
            stop_loss=stop_loss,
            take_profit=take_profit,
        )

        return {
            "order_id": order_result.get("order_id"),
            "entry_price": trade_data.get("entry_price", 0),
            "stop_loss": stop_loss,
            "take_profit": take_profit,
        }

    async def sync_whale_positions(
        self, db: Session, trader_address: str
    ) -> Dict[str, Any]:
        try:
            positions = await pacifica_client.get_positions(trader_address)
            return {"success": True, "positions": positions}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def manage_copied_position(
        self, db: Session, position: Position, current_price: float
    ) -> Dict[str, Any]:
        position.current_price = current_price

        if position.side.lower() == "long":
            position.pnl = (
                (current_price - position.entry_price)
                * position.size
                / position.entry_price
            )
        else:
            position.pnl = (
                (position.entry_price - current_price)
                * position.size
                / position.entry_price
            )

        position.pnl_pct = (
            (position.pnl / position.size) * 100 * position.leverage
            if position.size > 0
            else 0
        )

        actions_taken = []

        if position.stop_loss:
            if (
                position.side.lower() == "long" and current_price <= position.stop_loss
            ) or (
                position.side.lower() == "short" and current_price >= position.stop_loss
            ):
                await self._close_position(db, position)
                actions_taken.append("stop_loss_triggered")

        if position.take_profit:
            if (
                position.side.lower() == "long"
                and current_price >= position.take_profit
            ) or (
                position.side.lower() == "short"
                and current_price <= position.take_profit
            ):
                await self._close_position(db, position)
                actions_taken.append("take_profit_triggered")

        db.commit()

        return {
            "position_id": position.id,
            "current_price": current_price,
            "pnl": position.pnl,
            "pnl_pct": position.pnl_pct,
            "actions_taken": actions_taken,
        }

    async def _close_position(self, db: Session, position: Position) -> None:
        try:
            await pacifica_client.close_position(
                account_address=position.user.address,
                symbol=position.symbol,
                side="close",
            )

            position.status = "closed"
            position.closed_at = datetime.utcnow()

            await self._log_event(
                db,
                position.user_id,
                "position_closed",
                f"Closed {position.symbol} position. PnL: ${position.pnl:.2f}",
            )
        except Exception as e:
            await self._log_event(
                db,
                position.user_id,
                "close_failed",
                f"Failed to close position: {str(e)}",
            )

    async def _log_event(
        self,
        db: Session,
        user_id: int,
        event_type: str,
        message: str,
        metadata: Optional[str] = None,
    ) -> None:
        event = Event(
            user_id=user_id,
            event_type=event_type,
            message=message,
            event_metadata=metadata,
        )
        db.add(event)

    def _resolve_trader_equity(self, trader: Trader, trade_data: Dict[str, Any]) -> float:
        if trade_data.get("trader_equity") is not None:
            return max(float(trade_data["trader_equity"]), 1.0)

        if trade_data.get("account_equity") is not None:
            return max(float(trade_data["account_equity"]), 1.0)

        if trade_data.get("equity") is not None:
            return max(float(trade_data["equity"]), 1.0)

        position_size = abs(float(trade_data.get("size", 0) or 0))
        leverage = max(float(trade_data.get("leverage", 1) or 1), 1.0)

        if position_size > 0:
            return max(position_size / leverage, 1.0)

        return max(abs(float(trader.total_pnl or 0)), 1.0)


copy_engine = CopyEngine()
