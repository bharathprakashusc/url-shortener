from fastapi import APIRouter, HTTPException, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import secrets
import hashlib
import string
import logging

from backend.database import get_session
from backend.models import URL
from backend.schemas import ShortenRequest, ShortenResponse
from backend.utils.rate_limit import check_rate_limit

logger = logging.getLogger(__name__)
router = APIRouter()

CHARSET = string.ascii_letters + string.digits  # 62 characters
SHORT_CODE_LENGTH = 6
MAX_RETRIES = 3

def generate_short_code() -> str:
    """Generate a random 6-character short code."""
    return ''.join(secrets.choice(CHARSET) for _ in range(SHORT_CODE_LENGTH))

def hash_url(url: str) -> str:
    """Generate SHA-256 hash of URL for deduplication."""
    return hashlib.sha256(url.encode()).hexdigest()

@router.post("/shorten", response_model=ShortenResponse)
async def shorten_url(
    request: ShortenRequest,
    http_request: Request,
    session: AsyncSession = Depends(get_session)
):
    """
    Create a shortened URL.
    
    If the long_url already exists, return the existing short code (idempotent).
    Rate limited to 100 req/min per IP.
    """
    client_ip = http_request.client.host
    
    # Check rate limit (100 req/min for creation)
    await check_rate_limit(client_ip, "shorten", limit=100, window=60)
    
    long_url = request.url
    url_hash = hash_url(long_url)
    
    # Check for existing URL (idempotency)
    stmt = select(URL).where(URL.long_url_hash == url_hash)
    result = await session.execute(stmt)
    existing_url = result.scalar_one_or_none()
    
    if existing_url:
        return ShortenResponse(
            short_code=existing_url.short_code,
            short_url=f"https://{http_request.headers.get('host', 'localhost')}/{existing_url.short_code}",
            stats_secret=existing_url.stats_secret
        )
    
    # Generate new short code with collision retry
    short_code = None
    for attempt in range(MAX_RETRIES):
        candidate = generate_short_code()
        stmt = select(URL).where(URL.short_code == candidate)
        result = await session.execute(stmt)
        if not result.scalar_one_or_none():
            short_code = candidate
            break
    
    if not short_code:
        logger.error(f"Failed to generate unique short code after {MAX_RETRIES} retries")
        raise HTTPException(status_code=500, detail="Failed to generate short code")
    
    # Create new URL record
    stats_secret = secrets.token_hex(16)  # 32-char hex token for stats access
    new_url = URL(
        short_code=short_code,
        long_url=long_url,
        long_url_hash=url_hash,
        created_by_ip=client_ip,
        stats_secret=stats_secret
    )
    
    session.add(new_url)
    try:
        await session.commit()
    except Exception as e:
        await session.rollback()
        logger.error(f"Failed to create URL: {e}")
        raise HTTPException(status_code=500, detail="Failed to create short URL")
    
    return ShortenResponse(
        short_code=short_code,
        short_url=f"https://{http_request.headers.get('host', 'localhost')}/{short_code}",
        stats_secret=stats_secret
    )