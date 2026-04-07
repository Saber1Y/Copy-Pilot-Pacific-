from typing import List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.models import Trader, TraderScore, User, Follower
from app.services.pacifica import pacifica_client


class TraderScoringService:
    WEIGHTS = {
        "profitability": 0.30,
        "consistency": 0.25,
        "drawdown_control": 0.20,
        "leverage_discipline": 0.15,
        "activity_freshness": 0.10,
    }

    def calculate_trader_score(self, trader: Trader) -> Dict[str, Any]:
        profitability = self._calculate_profitability(trader)
        consistency = self._calculate_consistency(trader)
        drawdown_control = self._calculate_drawdown_control(trader)
        leverage_discipline = self._calculate_leverage_discipline(trader)
        activity_freshness = self._calculate_activity_freshness(trader)

        total_score = (
            profitability * self.WEIGHTS["profitability"]
            + consistency * self.WEIGHTS["consistency"]
            + drawdown_control * self.WEIGHTS["drawdown_control"]
            + leverage_discipline * self.WEIGHTS["leverage_discipline"]
            + activity_freshness * self.WEIGHTS["activity_freshness"]
        )

        risk_level = self._determine_risk_level(total_score, trader.avg_leverage)
        trading_style = self._determine_trading_style(trader)

        return {
            "profitability": profitability,
            "consistency": consistency,
            "drawdown_control": drawdown_control,
            "leverage_discipline": leverage_discipline,
            "activity_freshness": activity_freshness,
            "total_score": round(total_score, 2),
            "risk_level": risk_level,
            "trading_style": trading_style,
        }

    def _calculate_profitability(self, trader: Trader) -> float:
        if trader.total_trades == 0:
            return 0.0

        score = min(trader.win_rate / 100, 1.0)

        if trader.total_pnl > 0:
            pnl_factor = min(trader.total_pnl / 10000, 1.0)
            score = (score + pnl_factor) / 2

        return round(score * 100, 2)

    def _calculate_consistency(self, trader: Trader) -> float:
        if trader.total_trades < 10:
            return trader.total_trades * 5

        base_score = min(trader.consistency_score, 100)
        return round(base_score, 2)

    def _calculate_drawdown_control(self, trader: Trader) -> float:
        if trader.max_drawdown == 0:
            return 100.0

        if trader.max_drawdown < 5:
            return 100.0
        elif trader.max_drawdown < 10:
            return 80.0
        elif trader.max_drawdown < 20:
            return 60.0
        elif trader.max_drawdown < 30:
            return 40.0
        else:
            return 20.0

    def _calculate_leverage_discipline(self, trader: Trader) -> float:
        avg_leverage = trader.avg_leverage

        if avg_leverage <= 2:
            return 100.0
        elif avg_leverage <= 5:
            return 80.0
        elif avg_leverage <= 10:
            return 60.0
        elif avg_leverage <= 15:
            return 40.0
        else:
            return 20.0

    def _calculate_activity_freshness(self, trader: Trader) -> float:
        if not trader.last_active:
            return 0.0

        hours_since_active = (
            datetime.utcnow() - trader.last_active
        ).total_seconds() / 3600

        if hours_since_active < 24:
            return 100.0
        elif hours_since_active < 72:
            return 80.0
        elif hours_since_active < 168:
            return 60.0
        elif hours_since_active < 720:
            return 40.0
        else:
            return 20.0

    def _determine_risk_level(self, score: float, avg_leverage: float) -> str:
        if score >= 75 and avg_leverage <= 5:
            return "low"
        elif score >= 60 and avg_leverage <= 10:
            return "medium"
        else:
            return "high"

    def _determine_trading_style(self, trader: Trader) -> str:
        if trader.avg_leverage <= 2:
            return "swing trader"
        elif trader.avg_leverage <= 5:
            return "trend trader"
        elif trader.total_trades > 50:
            return "scalper"
        else:
            return "momentum trader"

    async def score_trader_from_api(self, account_address: str) -> Dict[str, Any]:
        try:
            trade_history = await pacifica_client.get_trade_history(
                account_address, limit=100
            )
            equity_history = await pacifica_client.get_equity_history(account_address)

            total_trades = len(trade_history)
            winning_trades = sum(1 for t in trade_history if t.get("pnl", 0) > 0)
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

            total_pnl = sum(t.get("pnl", 0) for t in trade_history)

            prices = [e.get("equity", 0) for e in equity_history]
            max_drawdown = self._calculate_max_drawdown(prices)

            leverage_values = [t.get("leverage", 1) for t in trade_history]
            avg_leverage = (
                sum(leverage_values) / len(leverage_values) if leverage_values else 1.0
            )

            consistency = self._calculate_trade_consistency(trade_history)

            return {
                "total_trades": total_trades,
                "win_rate": win_rate,
                "total_pnl": total_pnl,
                "max_drawdown": max_drawdown,
                "avg_leverage": avg_leverage,
                "consistency": consistency,
            }
        except Exception as e:
            return {"error": str(e)}

    def _calculate_max_drawdown(self, prices: List[float]) -> float:
        if not prices or len(prices) < 2:
            return 0.0

        peak = prices[0]
        max_dd = 0.0

        for price in prices:
            if price > peak:
                peak = price
            dd = (peak - price) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)

        return max_dd * 100

    def _calculate_trade_consistency(self, trades: List[Dict]) -> float:
        if not trades or len(trades) < 2:
            return 50.0

        pnls = [t.get("pnl", 0) for t in trades]
        winning_streak = 0
        max_streak = 0
        current_streak = 0

        for pnl in pnls:
            if pnl > 0:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0

        streak_score = min(max_streak / 5 * 100, 100)

        pnl_std = self._std_dev(pnls)
        avg_pnl = sum(pnls) / len(pnls)
        if avg_pnl > 0:
            cv = abs(pnl_std / avg_pnl) if avg_pnl != 0 else 1
            consistency = max(0, 100 - cv * 20)
        else:
            consistency = 50

        return (streak_score + consistency) / 2

    def _std_dev(self, values: List[float]) -> float:
        if not values:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return variance**0.5


trader_scoring = TraderScoringService()
