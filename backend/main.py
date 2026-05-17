from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.database import init_db
from backend.routes.urls import router as urls_router
from backend.routes.analytics import router as analytics_router
from backend.routes.redirect import router as redirect_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="URL Shortener API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Order matters: specific routes before the catch-all redirect
app.include_router(urls_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
app.include_router(redirect_router)  # handles /{code} — must be last