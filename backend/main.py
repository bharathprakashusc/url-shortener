from fastapi import FastAPI, HTTPException, Request, BackgroundTasks, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
import logging
import os

from backend.database import init_db, get_session
from backend.routes.shorten import router as shorten_router
from backend.routes.redirect import router as redirect_router
from backend.routes.stats import router as stats_router
from backend.middleware.rate_limit import RateLimitMiddleware

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    yield
    # Shutdown
    pass

app = FastAPI(title="URL Shortener", lifespan=lifespan)

# Add rate limiting middleware (100 req/min for creation, 1000 req/min for redirects per IP)
app.add_middleware(RateLimitMiddleware)

# Register routers
app.include_router(shorten_router, prefix="/api/v1", tags=["shorten"])
app.include_router(redirect_router, tags=["redirect"])
app.include_router(stats_router, prefix="/api/v1", tags=["stats"])

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, workers=4)