from typing import Dict, Any, Optional
from app.models.models import User, Follower, Trader, TraderScore
from sqlalchemy.orm import Session


class RiskEngine:
    RISK_MULTIPLIERS = {"safe": 0.3, "balanced": 0.6, "aggressive": 0.9}

    MAX_LEVERAGE = {"safe": 3.0, "balanced": 5.0, "aggressive": 10.0}

    DEFAULT_STOP_LOSS_PCT = {"safe": 0.02, "balanced": 0.03, "aggressive": 0.05}

    DEFAULT_TAKE_PROFIT_PCT = {"safe": 0.06, "balanced": 0.10, "aggressive": 0.15}

    def calculate_position_size(
        self,
        follower: User,
        trader_position_size: float,
        trader_equity: float,
        whale_leverage: float,
    ) -> Dict[str, Any]:
        risk_mode = follower.risk_mode or "balanced"
        risk_multiplier = self.RISK_MULTIPLIERS.get(risk_mode, 0.6)

        raw_size = (
            (follower.equity / max(trader_equity, 1))
            * trader_position_size
            * risk_multiplier
        )

        max_position = follower.equity * follower.max_position_pct
        final_size = min(raw_size, max_position)

        capped_leverage = min(whale_leverage, self.MAX_LEVERAGE.get(risk_mode, 3.0))
        capped_leverage = min(capped_leverage, follower.max_leverage)

        return {
            "size": final_size,
            "leverage": capped_leverage,
            "risk_mode": risk_mode,
            "original_size": trader_position_size,
            "original_leverage": whale_leverage,
        }

    def calculate_stop_loss(
        self, entry_price: float, side: str, risk_mode: str = "safe"
    ) -> Optional[float]:
        sl_pct = self.DEFAULT_STOP_LOSS_PCT.get(risk_mode, 0.02)

        if side.lower() == "long":
            return entry_price * (1 - sl_pct)
        else:
            return entry_price * (1 + sl_pct)

    def calculate_take_profit(
        self, entry_price: float, side: str, risk_mode: str = "safe"
    ) -> Optional[float]:
        tp_pct = self.DEFAULT_TAKE_PROFIT_PCT.get(risk_mode, 0.06)

        if side.lower() == "long":
            return entry_price * (1 + tp_pct)
        else:
            return entry_price * (1 - tp_pct)

    def should_copy_trade(
        self,
        follower: User,
        trader: Trader,
        trader_score: Optional[TraderScore],
        market_volatility: float = 0.0,
    ) -> Dict[str, Any]:
        reasons = []
        should_copy = True

        if trader_score and trader_score.total_score < 50:
            should_copy = False
            reasons.append(f"Trader score ({trader_score.total_score}) below threshold")

        if (
            trader_score
            and trader_score.risk_level == "high"
            and follower.risk_mode == "safe"
        ):
            should_copy = False
            reasons.append("High risk trader not suitable for safe mode")

        max_daily_loss_pct = follower.max_daily_loss_pct
        if market_volatility > max_daily_loss_pct:
            should_copy = False
            reasons.append(
                f"Market volatility ({market_volatility:.2%}) exceeds daily loss limit"
            )

        return {"should_copy": should_copy, "reasons": reasons}

    def adjust_for_volatility(
        self, size: float, market_volatility: float, risk_mode: str = "safe"
    ) -> float:
        volatility_factor = 1.0

        if market_volatility > 0.05:
            volatility_factor = 0.7
        elif market_volatility > 0.03:
            volatility_factor = 0.85

        if risk_mode == "safe":
            volatility_factor *= 0.8

        return size * volatility_factor


risk_engine = RiskEngine()
