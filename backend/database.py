import os
import asyncpg
from typing import AsyncGenerator
from contextlib import asynccontextmanager

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/urlshortener",
)

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            DATABASE_URL,
            min_size=5,
            max_size=20,
            command_timeout=30,
        )
    return _pool


async def init_db():
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS urls (
                id          BIGSERIAL PRIMARY KEY,
                short_code  VARCHAR(10) NOT NULL UNIQUE,
                long_url    TEXT NOT NULL,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_urls_short_code
            ON urls (short_code)
        """)
        # Partial index for idempotent creation lookups
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_urls_long_url
            ON urls (long_url)
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS clicks (
                id              BIGSERIAL PRIMARY KEY,
                short_code      VARCHAR(10) NOT NULL,
                clicked_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                country         VARCHAR(2),
                device_category VARCHAR(20),
                browser_family  VARCHAR(50),
                referrer_domain VARCHAR(255),
                CONSTRAINT fk_short_code
                    FOREIGN KEY (short_code)
                    REFERENCES urls (short_code)
                    ON DELETE CASCADE
            )
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_clicks_short_code
            ON clicks (short_code)
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_clicks_short_code_clicked_at
            ON clicks (short_code, clicked_at DESC)
        """)


async def get_conn() -> AsyncGenerator[asyncpg.Connection, None]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        yield conn