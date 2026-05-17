from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from backend.database import get_session
from backend.models import URL, Click

router = APIRouter()


@router.get("/{short_code}")
async def get_analytics(
    short_code: str,
    session: AsyncSession = Depends(get_session),
):
    """Get click analytics for a shortened URL"""
    stmt = select(URL).where(URL.short_code == short_code)
    result = await session.execute(stmt)
    url = result.scalars().first()

    if not url:
        raise HTTPException(status_code=404, detail="Short URL not found")

    stmt = select(Click).where(Click.url_id == url.id)
    result = await session.execute(stmt)
    clicks = result.scalars().all()

    return {
        "short_code": url.short_code,
        "original_url": url.original_url,
        "total_clicks": len(clicks),
        "created_at": url.created_at.isoformat(),
        "clicks": [click.to_dict() for click in clicks],
    }


@router.get("/")
async def get_all_analytics(
    session: AsyncSession = Depends(get_session),
):
    """Get analytics for all shortened URLs"""
    stmt = select(URL)
    result = await session.execute(stmt)
    urls = result.scalars().all()

    analytics = []
    for url in urls:
        stmt = select(Click).where(Click.url_id == url.id)
        result = await session.execute(stmt)
        clicks = result.scalars().all()
        
        analytics.append({
            "short_code": url.short_code,
            "original_url": url.original_url,
            "total_clicks": len(clicks),
            "created_at": url.created_at.isoformat(),
        })

    return analytics