from typing import Optional

from pydantic import BaseModel, Field

from app.models.models import RiskMode


class CreateTraderRequest(BaseModel):
    address: str = Field(min_length=1)
    name: str = Field(min_length=1)


class CreateUserRequest(BaseModel):
    address: str = Field(min_length=1)
    equity: float = Field(default=1000.0, gt=0)
    risk_mode: RiskMode = RiskMode.BALANCED


class UpdateUserSettingsRequest(BaseModel):
    risk_mode: Optional[RiskMode] = None
    max_leverage: Optional[float] = Field(default=None, gt=0)
    max_position_pct: Optional[float] = Field(default=None, gt=0, le=1)
    max_daily_loss_pct: Optional[float] = Field(default=None, gt=0, le=1)
    auto_tp_sl: Optional[bool] = None


class FollowTraderRequest(BaseModel):
    user_address: str = Field(min_length=1)
    trader_id: int = Field(gt=0)
    allocation_pct: float = Field(default=0.2, gt=0, le=1)
    max_leverage: Optional[float] = Field(default=None, gt=0)
    max_position_pct: Optional[float] = Field(default=None, gt=0, le=1)
    risk_mode: Optional[RiskMode] = None


class UnfollowTraderRequest(BaseModel):
    user_address: str = Field(min_length=1)
    trader_id: int = Field(gt=0)


class DemoSeedRequest(BaseModel):
    user_address: str = "0xcopy-demo-user"
    create_user: bool = True


class DemoBootstrapRequest(BaseModel):
    user_address: str = "0xcopy-demo-user"
    create_user: bool = True
    trader_id: Optional[int] = Field(default=None, gt=0)
    allocation_pct: float = Field(default=0.2, gt=0, le=1)
    max_leverage: float = Field(default=3.0, gt=0)
    max_position_pct: float = Field(default=0.1, gt=0, le=1)
    risk_mode: RiskMode = RiskMode.BALANCED
    create_trade: bool = True


class DemoTradeRequest(BaseModel):
    trader_id: int = Field(gt=0)
    symbol: str = Field(default="BTC-PERP", min_length=1)
    side: str = Field(default="long", pattern="^(long|short)$")
    size: float = Field(default=12000.0, gt=0)
    leverage: float = Field(default=8.0, gt=0)
    entry_price: float = Field(default=50000.0, gt=0)
    trader_equity: float = Field(default=100000.0, gt=0)


class DemoPriceUpdateRequest(BaseModel):
    user_address: str = Field(min_length=1)
    symbol: Optional[str] = None
    current_price: float = Field(gt=0)
