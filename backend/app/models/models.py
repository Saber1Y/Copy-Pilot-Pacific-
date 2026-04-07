
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Enum,
)
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from app.core.database import Base


class RiskMode(str, enum.Enum):
    SAFE = "safe"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


class Trader(Base):
    __tablename__ = "traders"

    id = Column(Integer, primary_key=True, index=True)
    address = Column(String, unique=True, index=True)
    name = Column(String)
    total_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)
    total_pnl = Column(Float, default=0.0)
    max_drawdown = Column(Float, default=0.0)
    avg_leverage = Column(Float, default=1.0)
    consistency_score = Column(Float, default=0.0)
    last_active = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    scores = relationship("TraderScore", back_populates="trader")
    followers = relationship("Follower", back_populates="trader")


class TraderScore(Base):
    __tablename__ = "trader_scores"

    id = Column(Integer, primary_key=True, index=True)
    trader_id = Column(Integer, ForeignKey("traders.id"))
    profitability = Column(Float, default=0.0)
    consistency = Column(Float, default=0.0)
    drawdown_control = Column(Float, default=0.0)
    leverage_discipline = Column(Float, default=0.0)
    activity_freshness = Column(Float, default=0.0)
    total_score = Column(Float, default=0.0)
    risk_level = Column(String, default="medium")
    trading_style = Column(String, default="unknown")
    calculated_at = Column(DateTime, default=datetime.utcnow)

    trader = relationship("Trader", back_populates="scores")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    address = Column(String, unique=True, index=True)
    equity = Column(Float, default=0.0)
    risk_mode = Column(String, default="balanced")
    max_leverage = Column(Float, default=3.0)
    max_position_pct = Column(Float, default=0.1)
    max_daily_loss_pct = Column(Float, default=0.05)
    auto_tp_sl = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    followers = relationship("Follower", back_populates="user")
    positions = relationship("Position", back_populates="user")
    events = relationship("Event", back_populates="user")


class Follower(Base):
    __tablename__ = "followers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    trader_id = Column(Integer, ForeignKey("traders.id"))
    allocation_pct = Column(Float, default=0.2)
    max_leverage = Column(Float, default=3.0)
    max_position_pct = Column(Float, default=0.1)
    risk_mode = Column(String, default="safe")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="followers")
    trader = relationship("Trader", back_populates="followers")


class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    symbol = Column(String)
    side = Column(String)
    size = Column(Float)
    entry_price = Column(Float)
    current_price = Column(Float)
    leverage = Column(Float)
    pnl = Column(Float, default=0.0)
    pnl_pct = Column(Float, default=0.0)
    stop_loss = Column(Float, nullable=True)
    take_profit = Column(Float, nullable=True)
    copied_from_trader_id = Column(Integer, ForeignKey("traders.id"), nullable=True)
    original_size = Column(Float, nullable=True)
    original_leverage = Column(Float, nullable=True)
    status = Column(String, default="open")
    opened_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="positions")


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    event_type = Column(String)
    message = Column(String)
    event_metadata = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="events")
