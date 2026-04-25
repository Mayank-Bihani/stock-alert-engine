import yfinance as yf
import json
from app.redis_client import redis_client

CACHE_TTL = 60  # seconds

async def get_price(ticker: str) -> float:
    cached = await redis_client.get(f"price:{ticker}")
    if cached:
        return float(cached)

    stock = yf.Ticker(ticker)
    data = stock.fast_info
    price = data.last_price

    if price is None:
        raise ValueError(f"Could not fetch price for {ticker}")

    await redis_client.setex(f"price:{ticker}", CACHE_TTL, str(price))
    return price