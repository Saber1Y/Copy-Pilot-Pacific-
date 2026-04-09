from typing import Any, Dict, Optional

from app.models.models import Trader, TraderScore, User


class RiskEngine:
    RISK_MULTIPLIERS = {"safe": 0.3, "balanced": 0.6, "aggressive": 0.9}

    MAX_LEVERAGE = {"safe": 3.0, "balanced": 5.0, "aggressive": 10.0}

    DEFAULT_MAX_POSITION_PCT = {"safe": 0.10, "balanced": 0.20, "aggressive": 0.20}

    DEFAULT_MAX_DAILY_LOSS_PCT = {"safe": 0.03, "balanced": 0.05, "aggressive": 0.05}

    DEFAULT_STOP_LOSS_PCT = {"safe": 0.02, "balanced": 0.03, "aggressive": 0.05}

    DEFAULT_TAKE_PROFIT_PCT = {"safe": 0.06, "balanced": 0.10, "aggressive": 0.15}

    def resolve_risk_mode(self, risk_mode: Optional[str]) -> str:
        return risk_mode or "balanced"

    def resolve_max_leverage(
        self, risk_mode: str, max_leverage: Optional[float] = None
    ) -> float:
        return (
            max_leverage
            if max_leverage is not None
            else self.MAX_LEVERAGE.get(risk_mode, 3.0)
        )

    def resolve_max_position_pct(
        self, risk_mode: str, max_position_pct: Optional[float] = None
    ) -> float:
        return (
            max_position_pct
            if max_position_pct is not None
            else self.DEFAULT_MAX_POSITION_PCT.get(risk_mode, 0.2)
        )

    def resolve_max_daily_loss_pct(
        self, risk_mode: str, max_daily_loss_pct: Optional[float] = None
    ) -> float:
        return (
            max_daily_loss_pct
            if max_daily_loss_pct is not None
            else self.DEFAULT_MAX_DAILY_LOSS_PCT.get(risk_mode, 0.05)
        )

    def calculate_position_size(
        self,
        follower: User,
        trader_position_size: float,
        trader_equity: float,
        whale_leverage: float,
        allocation_pct: float = 1.0,
        risk_mode: Optional[str] = None,
        max_position_pct: Optional[float] = None,
        max_leverage: Optional[float] = None,
    ) -> Dict[str, Any]:
        resolved_risk_mode = self.resolve_risk_mode(risk_mode or follower.risk_mode)
        risk_multiplier = self.RISK_MULTIPLIERS.get(resolved_risk_mode, 0.6)
        follower_equity = max(follower.equity or 0.0, 0.0)
        resolved_max_position_pct = self.resolve_max_position_pct(
            resolved_risk_mode,
            max_position_pct
            if max_position_pct is not None
            else follower.max_position_pct,
        )
        resolved_max_leverage = self.resolve_max_leverage(
            resolved_risk_mode,
            max_leverage if max_leverage is not None else follower.max_leverage,
        )
        allocation_cap = follower_equity * min(max(allocation_pct, 0.0), 1.0)

        raw_size = (
            (follower_equity / max(trader_equity, 1))
            * trader_position_size
            * risk_multiplier
        )

        max_position = follower_equity * resolved_max_position_pct
        final_size = max(min(raw_size, max_position, allocation_cap), 0.0)

        capped_leverage = min(
            whale_leverage, self.MAX_LEVERAGE.get(resolved_risk_mode, 3.0)
        )
        capped_leverage = min(capped_leverage, resolved_max_leverage)

        return {
            "size": final_size,
            "leverage": capped_leverage,
            "risk_mode": resolved_risk_mode,
            "allocation_pct": allocation_pct,
            "max_position_pct": resolved_max_position_pct,
            "original_size": trader_position_size,
            "original_leverage": whale_leverage,
        }

    def calculate_stop_loss(
        self, entry_price: float, side: str, risk_mode: str = "safe"
    ) -> Optional[float]:
        sl_pct = self.DEFAULT_STOP_LOSS_PCT.get(risk_mode, 0.02)

        if side.lower() == "long":
            return round(entry_price * (1 - sl_pct), 6)
        else:
            return round(entry_price * (1 + sl_pct), 6)

    def calculate_take_profit(
        self, entry_price: float, side: str, risk_mode: str = "safe"
    ) -> Optional[float]:
        tp_pct = self.DEFAULT_TAKE_PROFIT_PCT.get(risk_mode, 0.06)

        if side.lower() == "long":
            return round(entry_price * (1 + tp_pct), 6)
        else:
            return round(entry_price * (1 - tp_pct), 6)

    def should_copy_trade(
        self,
        follower: User,
        trader: Trader,
        trader_score: Optional[TraderScore],
        market_volatility: float = 0.0,
        risk_mode: Optional[str] = None,
        max_daily_loss_pct: Optional[float] = None,
    ) -> Dict[str, Any]:
        reasons = []
        should_copy = True
        resolved_risk_mode = self.resolve_risk_mode(risk_mode or follower.risk_mode)
        resolved_max_daily_loss_pct = self.resolve_max_daily_loss_pct(
            resolved_risk_mode,
            max_daily_loss_pct
            if max_daily_loss_pct is not None
            else follower.max_daily_loss_pct,
        )

        if trader_score and trader_score.total_score < 50:
            should_copy = False
            reasons.append(f"Trader score ({trader_score.total_score}) below threshold")

        if (
            trader_score
            and trader_score.risk_level == "high"
            and resolved_risk_mode == "safe"
        ):
            should_copy = False
            reasons.append("High risk trader not suitable for safe mode")

        if market_volatility > resolved_max_daily_loss_pct:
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
