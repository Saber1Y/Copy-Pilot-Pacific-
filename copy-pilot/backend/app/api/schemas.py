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
