import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime
from app.models.alert import Alert
from app.services.price_fetcher import get_price

async def evaluate_alerts(db: AsyncSession):
    result = await db.execute(select(Alert).where(Alert.is_active == True))
    alerts = result.scalars().all()

    for alert in alerts:
        try:
            current_price = await get_price(alert.ticker)
            triggered = False

            if alert.condition == "price_drop":
                # fetch reference price (buy price from portfolio — simplified: use Redis stored baseline)
                baseline = await get_baseline(alert.ticker)
                if baseline and ((baseline - current_price) / baseline * 100) >= alert.threshold:
                    triggered = True

            elif alert.condition == "price_rise":
                baseline = await get_baseline(alert.ticker)
                if baseline and ((current_price - baseline) / baseline * 100) >= alert.threshold:
                    triggered = True

            if triggered:
                alert.triggered_at = datetime.utcnow()
                alert.is_active = False
                await db.commit()
                await fire_webhook(alert, current_price)

        except Exception as e:
            print(f"Error evaluating alert {alert.id}: {e}")

async def get_baseline(ticker: str) -> float:
    from app.redis_client import redis_client
    val = await redis_client.get(f"baseline:{ticker}")
    return float(val) if val else None

async def fire_webhook(alert: Alert, current_price: float):
    if not alert.webhook_url:
        return
    payload = {
        "alert_id": alert.id,
        "ticker": alert.ticker,
        "condition": alert.condition,
        "threshold": alert.threshold,
        "current_price": current_price,
        "triggered_at": str(alert.triggered_at)
    }
    async with httpx.AsyncClient() as client:
        try:
            await client.post(alert.webhook_url, json=payload, timeout=5)
        except Exception as e:
            print(f"Webhook failed for alert {alert.id}: {e}")

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime
from app.models.alert import Alert
from app.models.portfolio import Portfolio
from app.services.price_fetcher import get_price
from app.redis_client import redis_client


async def evaluate_alerts(db: AsyncSession):
    result = await db.execute(select(Alert).where(Alert.is_active == True))
    alerts = result.scalars().all()

    print(f"[Alert Engine] Evaluating {len(alerts)} active alerts...")

    for alert in alerts:
        try:
            current_price = await get_price(alert.ticker)

            # Get baseline from portfolio (avg buy price for this user+ticker)
            port_result = await db.execute(
                select(Portfolio).where(
                    Portfolio.user_id == alert.user_id,
                    Portfolio.ticker == alert.ticker
                )
            )
            holdings = port_result.scalars().all()

            if not holdings:
                print(f"[Alert Engine] No holdings found for {alert.ticker}, skipping")
                continue

            avg_buy_price = sum(h.buy_price * h.quantity for h in holdings) / sum(h.quantity for h in holdings)

            triggered = False

            if alert.condition == "price_drop":
                drop_pct = ((avg_buy_price - current_price) / avg_buy_price) * 100
                print(f"[Alert Engine] {alert.ticker} drop_pct={drop_pct:.2f}% threshold={alert.threshold}%")
                if drop_pct >= alert.threshold:
                    triggered = True

            elif alert.condition == "price_rise":
                rise_pct = ((current_price - avg_buy_price) / avg_buy_price) * 100
                print(f"[Alert Engine] {alert.ticker} rise_pct={rise_pct:.2f}% threshold={alert.threshold}%")
                if rise_pct >= alert.threshold:
                    triggered = True

            if triggered:
                print(f"[Alert Engine] 🚨 Alert {alert.id} TRIGGERED for {alert.ticker}!")
                alert.triggered_at = datetime.utcnow()
                alert.is_active = False
                await db.commit()
                await fire_webhook(alert, current_price, avg_buy_price)

        except Exception as e:
            print(f"[Alert Engine] Error evaluating alert {alert.id}: {e}")


async def fire_webhook(alert: Alert, current_price: float, baseline: float):
    payload = {
        "alert_id": alert.id,
        "ticker": alert.ticker,
        "condition": alert.condition,
        "threshold": alert.threshold,
        "baseline_price": round(baseline, 2),
        "current_price": round(current_price, 2),
        "triggered_at": str(alert.triggered_at)
    }
    print(f"[Alert Engine] Firing webhook payload: {payload}")

    if not alert.webhook_url:
        print(f"[Alert Engine] No webhook URL set for alert {alert.id}, skipping HTTP call")
        return

    async with httpx.AsyncClient() as client:
        try:
            await client.post(alert.webhook_url, json=payload, timeout=5)
            print(f"[Alert Engine] Webhook fired successfully for alert {alert.id}")
        except Exception as e:
            print(f"[Alert Engine] Webhook failed for alert {alert.id}: {e}")