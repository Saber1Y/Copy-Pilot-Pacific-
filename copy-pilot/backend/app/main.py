from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import Optional

from app.api.schemas import (
    CreateTraderRequest,
    CreateUserRequest,
    DemoBootstrapRequest,
    DemoPriceUpdateRequest,
    DemoSeedRequest,
    DemoTradeRequest,
    FollowTraderRequest,
    UnfollowTraderRequest,
    UpdateUserSettingsRequest,
)
from app.core.config import settings
from app.core.database import engine, get_db, Base
from app.models.models import Event, Follower, Position, RiskMode, Trader, TraderScore, User
from app.services.demo import demo_service
from app.services.scoring import trader_scoring
from app.services.risk_engine import risk_engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def risk_mode_value(risk_mode) -> Optional[str]:
    if isinstance(risk_mode, RiskMode):
        return risk_mode.value
    return risk_mode


def get_latest_trader_score(db: Session, trader_id: int) -> Optional[TraderScore]:
    return (
        db.query(TraderScore)
        .filter(TraderScore.trader_id == trader_id)
        .order_by(TraderScore.calculated_at.desc())
        .first()
    )


def serialize_position(position: Position) -> dict:
    return {
        "id": position.id,
        "symbol": position.symbol,
        "side": position.side,
        "size": position.size,
        "entry_price": position.entry_price,
        "current_price": position.current_price,
        "leverage": position.leverage,
        "pnl": position.pnl,
        "pnl_pct": position.pnl_pct,
        "stop_loss": position.stop_loss,
        "take_profit": position.take_profit,
        "copied_from_trader_id": position.copied_from_trader_id,
        "original_size": position.original_size,
        "original_leverage": position.original_leverage,
        "opened_at": position.opened_at.isoformat() if position.opened_at else None,
        "closed_at": position.closed_at.isoformat() if position.closed_at else None,
        "status": position.status,
    }


def serialize_user(
    user: User,
    positions: Optional[list[Position]] = None,
    following_count: Optional[int] = None,
) -> dict:
    payload = {
        "id": user.id,
        "address": user.address,
        "equity": user.equity,
        "risk_mode": user.risk_mode,
        "max_leverage": user.max_leverage,
        "max_position_pct": user.max_position_pct,
        "max_daily_loss_pct": user.max_daily_loss_pct,
        "auto_tp_sl": user.auto_tp_sl,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }

    if positions is not None:
        payload["positions"] = [serialize_position(position) for position in positions]
    if following_count is not None:
        payload["following_count"] = following_count

    return payload


def serialize_trader(
    trader: Trader,
    score: Optional[TraderScore] = None,
    followers_count: Optional[int] = None,
) -> dict:
    payload = {
        "id": trader.id,
        "address": trader.address,
        "name": trader.name,
        "total_trades": trader.total_trades,
        "win_rate": trader.win_rate,
        "total_pnl": trader.total_pnl,
        "max_drawdown": trader.max_drawdown,
        "avg_leverage": trader.avg_leverage,
        "score": score.total_score if score else 0,
        "risk_level": score.risk_level if score else "unknown",
        "trading_style": score.trading_style if score else "unknown",
        "last_active": trader.last_active.isoformat() if trader.last_active else None,
        "created_at": trader.created_at.isoformat() if trader.created_at else None,
    }

    if followers_count is not None:
        payload["followers_count"] = followers_count

    return payload


def serialize_following(
    follower: Follower, trader: Trader, score: Optional[TraderScore] = None
) -> dict:
    return {
        "trader_id": trader.id,
        "trader_name": trader.name,
        "trader_address": trader.address,
        "allocation_pct": follower.allocation_pct,
        "max_leverage": follower.max_leverage,
        "max_position_pct": follower.max_position_pct,
        "risk_mode": follower.risk_mode,
        "score": score.total_score if score else 0,
        "is_active": follower.is_active,
    }


def serialize_event(event: Event) -> dict:
    return {
        "id": event.id,
        "type": event.event_type,
        "message": event.message,
        "metadata": event.event_metadata,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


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
        score = get_latest_trader_score(db, trader.id)
        result.append(serialize_trader(trader, score=score))
    return {"traders": sorted(result, key=lambda x: x["score"], reverse=True)}


@app.post("/api/v1/traders")
async def create_trader(
    payload: CreateTraderRequest, db: Session = Depends(get_db)
):
    existing = db.query(Trader).filter(Trader.address == payload.address).first()
    if existing:
        return {"trader": serialize_trader(existing), "message": "Trader already exists"}

    trader = Trader(address=payload.address, name=payload.name)
    db.add(trader)
    db.commit()
    db.refresh(trader)
    return {"trader": serialize_trader(trader), "message": "Trader created"}


@app.get("/api/v1/traders/{trader_id}")
async def get_trader(trader_id: int, db: Session = Depends(get_db)):
    trader = db.query(Trader).filter(Trader.id == trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    scores = get_latest_trader_score(db, trader_id)

    followers_count = (
        db.query(Follower)
        .filter(Follower.trader_id == trader_id, Follower.is_active == True)
        .count()
    )

    return serialize_trader(trader, score=scores, followers_count=followers_count)


@app.post("/api/v1/traders/{trader_id}/score")
async def score_trader(trader_id: int, db: Session = Depends(get_db)):
    trader = db.query(Trader).filter(Trader.id == trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    fresh_metrics = await trader_scoring.score_trader_from_api(trader.address)
    if "error" not in fresh_metrics:
        trader.total_trades = fresh_metrics["total_trades"]
        trader.win_rate = fresh_metrics["win_rate"]
        trader.total_pnl = fresh_metrics["total_pnl"]
        trader.max_drawdown = fresh_metrics["max_drawdown"]
        trader.avg_leverage = fresh_metrics["avg_leverage"]
        trader.consistency_score = fresh_metrics["consistency"]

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

    return {"scores": scores, "trader": serialize_trader(trader, score=trader_score)}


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
        **serialize_user(user, positions=positions, following_count=len(following)),
    }


@app.post("/api/v1/users")
async def create_user(
    payload: CreateUserRequest,
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.address == payload.address).first()
    if existing:
        return {"user": serialize_user(existing), "message": "User already exists"}

    risk_mode = risk_mode_value(payload.risk_mode)

    user = User(
        address=payload.address,
        equity=payload.equity,
        risk_mode=risk_mode,
        max_leverage=risk_engine.resolve_max_leverage(risk_mode),
        max_position_pct=risk_engine.resolve_max_position_pct(risk_mode),
        max_daily_loss_pct=risk_engine.resolve_max_daily_loss_pct(risk_mode),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": serialize_user(user), "message": "User created"}


@app.put("/api/v1/users/{address}/settings")
async def update_user_settings(
    address: str,
    payload: UpdateUserSettingsRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.address == address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    risk_mode = risk_mode_value(payload.risk_mode)
    if risk_mode is not None:
        user.risk_mode = risk_mode
        if payload.max_leverage is None:
            user.max_leverage = risk_engine.resolve_max_leverage(risk_mode)
        if payload.max_position_pct is None:
            user.max_position_pct = risk_engine.resolve_max_position_pct(risk_mode)
        if payload.max_daily_loss_pct is None:
            user.max_daily_loss_pct = risk_engine.resolve_max_daily_loss_pct(risk_mode)

    if payload.max_leverage is not None:
        user.max_leverage = payload.max_leverage
    if payload.max_position_pct is not None:
        user.max_position_pct = payload.max_position_pct
    if payload.max_daily_loss_pct is not None:
        user.max_daily_loss_pct = payload.max_daily_loss_pct
    if payload.auto_tp_sl is not None:
        user.auto_tp_sl = payload.auto_tp_sl

    db.commit()
    db.refresh(user)
    return {"user": serialize_user(user), "message": "Settings updated"}


@app.post("/api/v1/follow")
async def follow_trader(
    payload: FollowTraderRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.address == payload.user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    trader = db.query(Trader).filter(Trader.id == payload.trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    score = get_latest_trader_score(db, trader.id)
    follow_risk_mode = risk_mode_value(payload.risk_mode) or user.risk_mode

    existing = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.trader_id == payload.trader_id)
        .first()
    )

    if existing:
        existing.is_active = True
        existing.allocation_pct = payload.allocation_pct
        existing.max_leverage = payload.max_leverage or user.max_leverage
        existing.max_position_pct = payload.max_position_pct or user.max_position_pct
        existing.risk_mode = follow_risk_mode
        db.commit()
        db.refresh(existing)
        return {
            "message": "Already following, updated settings",
            "following": serialize_following(existing, trader, score=score),
        }

    follower = Follower(
        user_id=user.id,
        trader_id=payload.trader_id,
        allocation_pct=payload.allocation_pct,
        max_leverage=payload.max_leverage or user.max_leverage,
        max_position_pct=payload.max_position_pct or user.max_position_pct,
        risk_mode=follow_risk_mode,
    )
    db.add(follower)
    db.commit()
    db.refresh(follower)

    return {
        "message": f"Now following {trader.name}",
        "following": serialize_following(follower, trader, score=score),
    }


@app.delete("/api/v1/follow")
async def unfollow_trader(
    payload: UnfollowTraderRequest, db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.address == payload.user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    follower = (
        db.query(Follower)
        .filter(Follower.user_id == user.id, Follower.trader_id == payload.trader_id)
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
        score = get_latest_trader_score(db, trader.id)
        result.append(serialize_following(f, trader, score=score))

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
        "positions": [serialize_position(position) for position in positions]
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
        "events": [serialize_event(event) for event in events]
    }


@app.get("/api/v1/simulate")
async def simulate_copy(
    follower_equity: float,
    whale_position_size: float,
    whale_leverage: float,
    whale_equity: float = 50000.0,
    allocation_pct: float = 0.2,
    risk_mode: RiskMode = RiskMode.SAFE,
):
    resolved_risk_mode = risk_mode_value(risk_mode)
    user = User(
        equity=follower_equity,
        risk_mode=resolved_risk_mode,
        max_leverage=risk_engine.resolve_max_leverage(resolved_risk_mode),
        max_position_pct=risk_engine.resolve_max_position_pct(resolved_risk_mode),
        max_daily_loss_pct=risk_engine.resolve_max_daily_loss_pct(resolved_risk_mode),
    )

    result = risk_engine.calculate_position_size(
        follower=user,
        trader_position_size=whale_position_size,
        trader_equity=whale_equity,
        whale_leverage=whale_leverage,
        allocation_pct=allocation_pct,
        risk_mode=resolved_risk_mode,
    )

    entry_price = 50000.0
    result["stop_loss"] = risk_engine.calculate_stop_loss(
        entry_price=entry_price, side="long", risk_mode=resolved_risk_mode
    )
    result["take_profit"] = risk_engine.calculate_take_profit(
        entry_price=entry_price, side="long", risk_mode=resolved_risk_mode
    )

    return {
        "follower_equity": follower_equity,
        "whale_position_size": whale_position_size,
        "whale_leverage": whale_leverage,
        "allocation_pct": allocation_pct,
        "risk_mode": resolved_risk_mode,
        "result": result,
    }


@app.post("/api/v1/demo/seed")
async def seed_demo_environment(
    payload: DemoSeedRequest,
    db: Session = Depends(get_db),
):
    result = demo_service.seed_demo_data(
        db,
        user_address=payload.user_address,
        create_user=payload.create_user,
    )

    return {
        "message": "Demo data ready",
        "traders": [
            serialize_trader(trader, score=result["scores"].get(trader.id))
            for trader in result["traders"]
        ],
        "user": serialize_user(result["user"]) if result["user"] else None,
    }


@app.post("/api/v1/demo/bootstrap")
async def bootstrap_demo_environment(
    payload: DemoBootstrapRequest,
    db: Session = Depends(get_db),
):
    try:
        result = await demo_service.bootstrap_demo_workspace(
            db,
            user_address=payload.user_address,
            create_user=payload.create_user,
            trader_id=payload.trader_id,
            allocation_pct=payload.allocation_pct,
            max_leverage=payload.max_leverage,
            max_position_pct=payload.max_position_pct,
            risk_mode=risk_mode_value(payload.risk_mode) or "balanced",
            create_trade=payload.create_trade,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return {
        "message": "Demo workspace ready",
        "traders": [
            serialize_trader(trader, score=result["seeded"]["scores"].get(trader.id))
            for trader in result["seeded"]["traders"]
        ],
        "user": serialize_user(result["user"]),
        "selected_trader": serialize_trader(
            result["selected_trader"],
            score=result["selected_trader_score"],
        ),
        "following": [
            serialize_following(
                follower,
                db.query(Trader).filter(Trader.id == follower.trader_id).first(),
                score=get_latest_trader_score(db, follower.trader_id),
            )
            for follower in result["following"]
        ],
        "positions": [serialize_position(position) for position in result["positions"]],
        "events": [serialize_event(event) for event in result["events"]],
        "trade_result": result["trade_result"],
    }


@app.post("/api/v1/demo/trade")
async def trigger_demo_trade(
    payload: DemoTradeRequest,
    db: Session = Depends(get_db),
):
    trader = db.query(Trader).filter(Trader.id == payload.trader_id).first()
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    if get_latest_trader_score(db, trader.id) is None:
        demo_service.ensure_trader_score(db, trader)

    trade_data = {
        "symbol": payload.symbol,
        "side": payload.side,
        "size": payload.size,
        "leverage": payload.leverage,
        "entry_price": payload.entry_price,
        "trader_equity": payload.trader_equity,
    }

    result = await demo_service.process_demo_trade(db, trader, trade_data)
    return {
        "message": "Demo trade processed",
        "trade": trade_data,
        "result": result,
    }


@app.post("/api/v1/demo/price")
async def update_demo_price(
    payload: DemoPriceUpdateRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.address == payload.user_address).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    updates = await demo_service.update_market_price(
        db,
        user=user,
        current_price=payload.current_price,
        symbol=payload.symbol,
    )

    positions = (
        db.query(Position)
        .filter(Position.user_id == user.id, Position.status == "open")
        .all()
    )
    events = (
        db.query(Event)
        .filter(Event.user_id == user.id)
        .order_by(Event.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "message": "Demo market price updated",
        "updates": updates,
        "positions": [serialize_position(position) for position in positions],
        "events": [serialize_event(event) for event in events],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
