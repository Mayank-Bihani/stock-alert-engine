from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel
from app.database import get_db
from app.models.portfolio import Portfolio
from app.models.user import User
from app.auth import get_current_user
from app.services.price_fetcher import get_price

router = APIRouter()

class PortfolioCreate(BaseModel):
    ticker: str
    quantity: float
    buy_price: float

@router.post("/", status_code=201)
async def add_holding(
    payload: PortfolioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    holding = Portfolio(
        user_id=current_user.id,
        ticker=payload.ticker.upper(),
        quantity=payload.quantity,
        buy_price=payload.buy_price
    )
    db.add(holding)
    await db.commit()
    await db.refresh(holding)
    return holding

@router.get("/")
async def get_holdings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Portfolio).where(Portfolio.user_id == current_user.id))
    return result.scalars().all()

@router.delete("/{holding_id}")
async def delete_holding(
    holding_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Portfolio).where(Portfolio.id == holding_id, Portfolio.user_id == current_user.id))
    holding = result.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    await db.delete(holding)
    await db.commit()
    return {"message": "Deleted successfully"}

@router.get("/pnl")
async def get_pnl(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Portfolio).where(Portfolio.user_id == current_user.id))
    holdings = result.scalars().all()

    total_invested = 0
    total_current = 0
    breakdown = []

    for h in holdings:
        current_price = await get_price(h.ticker)
        invested = h.buy_price * h.quantity
        current_value = current_price * h.quantity
        pnl = current_value - invested
        pnl_pct = (pnl / invested) * 100

        breakdown.append({
            "ticker": h.ticker,
            "quantity": h.quantity,
            "buy_price": h.buy_price,
            "current_price": round(current_price, 2),
            "invested": round(invested, 2),
            "current_value": round(current_value, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round(pnl_pct, 2)
        })

        total_invested += invested
        total_current += current_value

    return {
        "total_invested": round(total_invested, 2),
        "total_current_value": round(total_current, 2),
        "total_pnl": round(total_current - total_invested, 2),
        "total_pnl_pct": round(((total_current - total_invested) / total_invested) * 100, 2),
        "holdings": breakdown
    }