from fastapi import FastAPI
from app.routes import users, portfolio, alerts

app = FastAPI(
    title="Stock Alert Engine",
    description="Track portfolios and get alerted on custom conditions",
    version="1.0.0"
)

app.include_router(users.router, prefix="/users", tags=["Users"])
app.include_router(portfolio.router, prefix="/portfolio", tags=["Portfolio"])
app.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])

@app.get("/health")
async def health():
    return {"status": "ok"}