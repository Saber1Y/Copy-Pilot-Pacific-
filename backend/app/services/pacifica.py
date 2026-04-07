import httpx
import asyncio
import json
from typing import Optional, Dict, Any, List
from app.core.config import settings


class PacificaClient:
    def __init__(self, api_key: Optional[str] = None, secret_key: Optional[str] = None):
        self.api_url = settings.PACIFICA_API_URL
        self.api_key = api_key or settings.PACIFICA_API_KEY
        self.secret_key = secret_key or settings.PACIFICA_SECRET_KEY
        self.ws_url = settings.PACIFICA_WS_URL
        self._ws = None

    async def get_account_info(self, account_address: str) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/accounts/{account_address}",
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json()

    async def get_positions(self, account_address: str) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/accounts/{account_address}/positions",
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json().get("positions", [])

    async def get_trade_history(
        self, account_address: str, limit: int = 100
    ) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/accounts/{account_address}/trades",
                params={"limit": limit},
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json().get("trades", [])

    async def get_equity_history(self, account_address: str) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/accounts/{account_address}/equity-history",
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json().get("history", [])

    async def create_market_order(
        self,
        account_address: str,
        symbol: str,
        side: str,
        size: float,
        leverage: float = 1.0,
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_url}/orders",
                json={
                    "account_address": account_address,
                    "symbol": symbol,
                    "side": side,
                    "type": "market",
                    "size": size,
                    "leverage": leverage,
                },
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json()

    async def create_order_with_tp_sl(
        self,
        account_address: str,
        symbol: str,
        side: str,
        size: float,
        leverage: float = 1.0,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            order_data = {
                "account_address": account_address,
                "symbol": symbol,
                "side": side,
                "type": "market",
                "size": size,
                "leverage": leverage,
            }
            if stop_loss:
                order_data["stop_loss"] = stop_loss
            if take_profit:
                order_data["take_profit"] = take_profit

            response = await client.post(
                f"{self.api_url}/orders",
                json=order_data,
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json()

    async def close_position(
        self, account_address: str, symbol: str, side: str
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_url}/orders",
                json={
                    "account_address": account_address,
                    "symbol": symbol,
                    "side": "close",
                    "type": "market",
                },
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json()

    async def get_markets(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/markets",
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            return response.json().get("markets", [])

    async def get_market_price(self, symbol: str) -> float:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/markets/{symbol}/price",
                headers={"X-API-Key": self.api_key} if self.api_key else {},
            )
            data = response.json()
            return float(data.get("price", 0))


pacifica_client = PacificaClient()
