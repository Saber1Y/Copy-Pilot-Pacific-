from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.core.config import settings
from app.core.database import engine, get_db, Base
from app.models.models import User, Trader, Follower, Position, Event, TraderScore
from app.services.pacifica import pacifica_client
from app.services.scoring import trader_scoring
from app.services.risk_engine import risk_engine
from app.services.copy_engine import copy_engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "CopyPilot API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/api/v1/traders")
async def get_traders(db: Session = Depends(get_db)):
    traders = db.query(Trader).all()
    result = []
    for trader in traders:
        score = (
            db.query(TraderScore)
            .filter(TraderScore.trader_id == trader.id)
            .order_by(TraderScore.calculated_at.desc())
            .first()
        )
        result.append(
            {
                "id": trader.id,
                "address": trader.address,
                "name": trader.name,
                "total_trades": trader.total_trades,
                "win_rate": trader.win_rate,
                "total_pnl": trader.total_pnl,
                "score": score.total_score if score else 0,
                "risk_level": score.risk_level if score else "unknown",
                "trading_style": score.trading_style if score else "unknown",
                "last_active": trader.last_active.isoformat()
                if trader.last_active
                else None,
            }
        )
    return {"traders": sorted(result, key=lambda x: x["score"], reverse=True)}


@app.post("/api/v1/traders")
async def create_trader(address: str, name: str, db: Session = Depends(get_db)):
    existing = db.query(Trader).filter(Trader.address == address).first()
    if existing:
        return {"trader": existing, "message": "Trader already exists"}

    trader = Trader(address=address, name=name)
    db.add(trader)
    db.commit()
    db.refresh(trader)
    return {"trader": trader, "message": "Trader created"}


@app.get("/api/v1/traders/{trader_id}")
async def get_trader(trader_id: int, db: Session = Depends(get_db)):
    trader = db.query(Trader).filter(Trader.id == trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    scores = (
        db.query(TraderScore)
        .filter(TraderScore.trader_id == trader_id)
        .order_by(TraderScore.calculated_at.desc())
        .first()
    )

    followers_count = (
        db.query(Follower)
        .filter(Follower.trader_id == trader_id, Follower.is_active == True)
        .count()
    )

    return {
        "id": trader.id,
        "address": trader.address,
        "name": trader.name,
        "total_trades": trader.total_trades,
        "win_rate": trader.win_rate,
        "total_pnl": trader.total_pnl,
        "max_drawdown": trader.max_drawdown,
        "avg_leverage": trader.avg_leverage,
        "score": scores.total_score if scores else 0,
        "risk_level": scores.risk_level if scores else "unknown",
        "trading_style": scores.trading_style if scores else "unknown",
        "followers_count": followers_count,
        "last_active": trader.last_active.isoformat() if trader.last_active else None,
    }


@app.post("/api/v1/traders/{trader_id}/score")
async def score_trader(trader_id: int, db: Session = Depends(get_db)):
    trader = db.query(Trader).filter(Trader.id == trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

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

    return {"scores": scores}


@app.get("/api/v1/users/{address}")
async def get_user(address: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.address == address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    positions = (
        db.query(Position)
        .filter(Position.user_id == user.id, Position.status == "open")
        .all()
    )

    following = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.is_active == True)
        .all()
    )

    return {
        "id": user.id,
        "address": user.address,
        "equity": user.equity,
        "risk_mode": user.risk_mode,
        "max_leverage": user.max_leverage,
        "max_position_pct": user.max_position_pct,
        "max_daily_loss_pct": user.max_daily_loss_pct,
        "auto_tp_sl": user.auto_tp_sl,
        "positions": [
            {
                "id": p.id,
                "symbol": p.symbol,
                "side": p.side,
                "size": p.size,
                "entry_price": p.entry_price,
                "current_price": p.current_price,
                "leverage": p.leverage,
                "pnl": p.pnl,
                "pnl_pct": p.pnl_pct,
                "stop_loss": p.stop_loss,
                "take_profit": p.take_profit,
                "copied_from": p.copied_from_trader_id,
            }
            for p in positions
        ],
        "following_count": len(following),
    }


@app.post("/api/v1/users")
async def create_user(
    address: str,
    equity: float = 1000.0,
    risk_mode: str = "balanced",
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.address == address).first()
    if existing:
        return {"user": existing, "message": "User already exists"}

    user = User(
        address=address,
        equity=equity,
        risk_mode=risk_mode,
        max_leverage=risk_engine.MAX_LEVERAGE.get(risk_mode, 3.0),
        max_position_pct=0.1 if risk_mode == "safe" else 0.2,
        max_daily_loss_pct=0.03 if risk_mode == "safe" else 0.05,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": user, "message": "User created"}


@app.put("/api/v1/users/{address}/settings")
async def update_user_settings(
    address: str,
    risk_mode: Optional[str] = None,
    max_leverage: Optional[float] = None,
    max_position_pct: Optional[float] = None,
    max_daily_loss_pct: Optional[float] = None,
    auto_tp_sl: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.address == address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if risk_mode is not None:
        user.risk_mode = risk_mode
        user.max_leverage = risk_engine.MAX_LEVERAGE.get(risk_mode, 3.0)
    if max_leverage is not None:
        user.max_leverage = max_leverage
    if max_position_pct is not None:
        user.max_position_pct = max_position_pct
    if max_daily_loss_pct is not None:
        user.max_daily_loss_pct = max_daily_loss_pct
    if auto_tp_sl is not None:
        user.auto_tp_sl = auto_tp_sl

    db.commit()
    db.refresh(user)
    return {"user": user, "message": "Settings updated"}


@app.post("/api/v1/follow")
async def follow_trader(
    user_address: str,
    trader_id: int,
    allocation_pct: float = 0.2,
    max_leverage: Optional[float] = None,
    max_position_pct: Optional[float] = None,
    risk_mode: Optional[str] = None,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.address == user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    trader = db.query(Trader).filter(Trader.id == trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    existing = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.trader_id == trader_id)
        .first()
    )

    if existing:
        existing.is_active = True
        existing.allocation_pct = allocation_pct
        db.commit()
        return {"message": "Already following, updated settings"}

    follower = Follower(
        user_id=user.id,
        trader_id=trader_id,
        allocation_pct=allocation_pct,
        max_leverage=max_leverage or user.max_leverage,
        max_position_pct=max_position_pct or user.max_position_pct,
        risk_mode=risk_mode or user.risk_mode,
    )
    db.add(follower)
    db.commit()

    return {"message": f"Now following {trader.name}"}


@app.delete("/api/v1/follow")
async def unfollow_trader(
    user_address: str, trader_id: int, db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.address == user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    follower = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.trader_id == trader_id)
        .first()
    )

    if follower:
        follower.is_active = False
        db.commit()
        return {"message": "Unfollowed trader"}

    return {"message": "Not following this trader"}


@app.get("/api/v1/follow/{user_address}")
async def get_following(user_address: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.address == user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    following = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.is_active == True)
        .all()
    )

    result = []
    for f in following:
        trader = db.query(Trader).filter(Trader.id == f.trader_id).first()
        score = (
            db.query(TraderScore)
            .filter(TraderScore.trader_id == trader.id)
            .order_by(TraderScore.calculated_at.desc())
            .first()
        )

        result.append(
            {
                "trader_id": trader.id,
                "trader_name": trader.name,
                "trader_address": trader.address,
                "allocation_pct": f.allocation_pct,
                "max_leverage": f.max_leverage,
                "risk_mode": f.risk_mode,
                "score": score.total_score if score else 0,
            }
        )

    return {"following": result}


@app.get("/api/v1/positions/{user_address}")
async def get_positions(user_address: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.address == user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    positions = (
        db.query(Position)
        .filter(Position.user_id == user.id, Position.status == "open")
        .all()
    )

    return {
        "positions": [
            {
                "id": p.id,
                "symbol": p.symbol,
                "side": p.side,
                "size": p.size,
                "entry_price": p.entry_price,
                "current_price": p.current_price,
                "leverage": p.leverage,
                "pnl": p.pnl,
                "pnl_pct": p.pnl_pct,
                "stop_loss": p.stop_loss,
                "take_profit": p.take_profit,
                "copied_from_trader_id": p.copied_from_trader_id,
                "original_size": p.original_size,
                "original_leverage": p.original_leverage,
                "opened_at": p.opened_at.isoformat() if p.opened_at else None,
            }
            for p in positions
        ]
    }


@app.get("/api/v1/events/{user_address}")
async def get_events(user_address: str, limit: int = 50, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.address == user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    events = (
        db.query(Event)
        .filter(Event.user_id == user.id)
        .order_by(Event.created_at.desc())
        .limit(limit)
        .all()
    )

    return {
        "events": [
            {
                "id": e.id,
                "type": e.event_type,
                "message": e.message,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ]
    }


@app.get("/api/v1/simulate")
async def simulate_copy(
    follower_equity: float,
    whale_position_size: float,
    whale_leverage: float,
    whale_equity: float = 50000.0,
    risk_mode: str = "safe",
):
    user = User(equity=follower_equity, risk_mode=risk_mode)

    result = risk_engine.calculate_position_size(
        follower=user,
        trader_position_size=whale_position_size,
        trader_equity=whale_equity,
        whale_leverage=whale_leverage,
    )

    entry_price = 50000.0
    result["stop_loss"] = risk_engine.calculate_stop_loss(
        entry_price=entry_price, side="long", risk_mode=risk_mode
    )
    result["take_profit"] = risk_engine.calculate_take_profit(
        entry_price=entry_price, side="long", risk_mode=risk_mode
    )

    return {
        "follower_equity": follower_equity,
        "whale_position_size": whale_position_size,
        "whale_leverage": whale_leverage,
        "risk_mode": risk_mode,
        "result": result,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
