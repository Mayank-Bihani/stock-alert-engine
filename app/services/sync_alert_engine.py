import httpx
from sqlalchemy.orm import Session
from sqlalchemy import select
from datetime import datetime
import yfinance as yf
import os

from app.models.alert import Alert
from app.models.portfolio import Portfolio


def get_price_sync(ticker: str) -> float:
    stock = yf.Ticker(ticker)
    price = stock.fast_info.last_price
    if price is None:
        raise ValueError(f"Could not fetch price for {ticker}")
    return float(price)


def evaluate_alerts_sync(db: Session):
    alerts = db.execute(
        select(Alert).where(Alert.is_active == True)
    ).scalars().all()

    print(f"[Alert Engine] Evaluating {len(alerts)} active alerts...")

    for alert in alerts:
        try:
            current_price = get_price_sync(alert.ticker)

            holdings = db.execute(
                select(Portfolio).where(
                    Portfolio.user_id == alert.user_id,
                    Portfolio.ticker == alert.ticker
                )
            ).scalars().all()

            if not holdings:
                print(f"[Alert Engine] No holdings for {alert.ticker}, skipping")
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
                db.commit()
                fire_webhook_sync(alert, current_price, avg_buy_price)

        except Exception as e:
            print(f"[Alert Engine] Error on alert {alert.id}: {e}")


def fire_webhook_sync(alert: Alert, current_price: float, baseline: float):
    payload = {
        "alert_id": alert.id,
        "ticker": alert.ticker,
        "condition": alert.condition,
        "threshold": alert.threshold,
        "baseline_price": round(baseline, 2),
        "current_price": round(current_price, 2),
        "triggered_at": str(alert.triggered_at)
    }
    print(f"[Alert Engine] Webhook payload: {payload}")

    if not alert.webhook_url:
        print(f"[Alert Engine] No webhook URL for alert {alert.id}, skipping")
        return

    try:
        with httpx.Client() as client:
            client.post(alert.webhook_url, json=payload, timeout=5)
            print(f"[Alert Engine] Webhook fired for alert {alert.id}")
    except Exception as e:
        print(f"[Alert Engine] Webhook failed for alert {alert.id}: {e}")