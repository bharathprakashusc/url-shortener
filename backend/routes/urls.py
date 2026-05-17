from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import string
import random

from backend.database import get_session
from backend.models import URL, Click

router = APIRouter()


def generate_short_code(length: int = 6) -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


@router.post("/shorten")
async def shorten_url(
    request: dict,
    session: AsyncSession = Depends(get_session),
):
    """Create a shortened URL"""
    if not isinstance(request, dict) or "original_url" not in request:
        raise HTTPException(status_code=400, detail="original_url is required")

    original_url = request.get("original_url")
    if not original_url:
        raise HTTPException(status_code=400, detail="original_url cannot be empty")

    short_code = generate_short_code()
    
    # Ensure uniqueness
    while True:
        stmt = select(URL).where(URL.short_code == short_code)
        existing = await session.execute(stmt)
        if not existing.scalars().first():
            break
        short_code = generate_short_code()

    new_url = URL(short_code=short_code, original_url=original_url)
    session.add(new_url)
    await session.commit()
    await session.refresh(new_url)

    return {
        "short_code": new_url.short_code,
        "original_url": new_url.original_url,
        "created_at": new_url.created_at.isoformat(),
    }


@router.get("/{short_code}")
async def redirect_url(
    short_code: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Redirect to original URL and record click"""
    stmt = select(URL).where(URL.short_code == short_code)
    result = await session.execute(stmt)
    url = result.scalars().first()

    if not url or not url.is_active:
        raise HTTPException(status_code=404, detail="Short URL not found")

    # Record click
    click = Click(
        url_id=url.id,
        user_agent=request.headers.get("user-agent"),
        referrer=request.headers.get("referer"),
        ip_address=request.client.host if request.client else None,
    )
    session.add(click)
    await session.commit()

    return {"redirect_url": url.original_url}


@router.get("/info/{short_code}")
async def get_url_info(
    short_code: str,
    session: AsyncSession = Depends(get_session),
):
    """Get information about a shortened URL"""
    stmt = select(URL).where(URL.short_code == short_code)
    result = await session.execute(stmt)
    url = result.scalars().first()

    if not url:
        raise HTTPException(status_code=404, detail="Short URL not found")

    return url.to_dict()