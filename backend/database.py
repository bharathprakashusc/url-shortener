from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool
import os
from backend.models import Base

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://user:password@localhost/shortener")

# Use asyncpg for async PostgreSQL support
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    poolclass=NullPool,  # Disable connection pooling for serverless; use external pool if needed
    connect_args={"timeout": 10}
)

async_session_maker = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

async def init_db():
    """Initialize database schema."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def get_session() -> AsyncSession:
    """Dependency to get async session."""
    async with async_session_maker() as session:
        yield session