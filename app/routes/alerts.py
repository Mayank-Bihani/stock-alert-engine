from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.alert import Alert
from app.models.user import User
from app.auth import get_current_user

router = APIRouter()

class AlertCreate(BaseModel):
    ticker: str
    condition: str        # "price_drop", "price_rise", "drawdown"
    threshold: float      # percentage e.g. 5.0
    webhook_url: Optional[str] = None

@router.post("/", status_code=201)
async def create_alert(
    payload: AlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = Alert(
        user_id=current_user.id,
        ticker=payload.ticker.upper(),
        condition=payload.condition,
        threshold=payload.threshold,
        webhook_url=payload.webhook_url
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert

@router.get("/")
async def get_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Alert).where(Alert.user_id == current_user.id))
    return result.scalars().all()

@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id, Alert.user_id == current_user.id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    await db.delete(alert)
    await db.commit()
    return {"message": "Deleted successfully"}