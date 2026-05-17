from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timedelta
import logging

from backend.database import get_session
from backend.models import URL, Click
from backend.schemas import StatsResponse, ClickStats

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/{short_code}/stats", response_model=StatsResponse)
async def get_stats(
    short_code: str,
    secret: str = Query(..., description="Stats secret token (required for access)"),
    session: AsyncSession = Depends(get_session)
):
    """
    Get analytics for a shortened URL.
    
    Requires the stats_secret token generated at creation time.
    This prevents unauthorized enumeration of analytics.
    """
    # Look up short code
    stmt = select(URL).where(URL.short_code == short_code)
    result = await session.execute(stmt)
    url_record = result.scalar_one_or_none()
    
    if not url_record:
        raise HTTPException(status_code=404, detail="Short URL not found")
    
    # Verify stats secret (prevents unauthorized access)
    if url_record.stats_secret != secret:
        raise HTTPException(status_code=403, detail="Invalid stats token")
    
    # Get total clicks
    stmt = select(func.count(Click.id)).where(Click.url_id == url_record.id)
    result = await session.execute(stmt)
    total_clicks = result.scalar() or 0
    
    # Get clicks by country (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    stmt = select(
        Click.country,
        func.count(Click.id).label("count")
    ).where(
        (Click.url_id == url_record.id) &
        (Click.clicked_at >= thirty_days_ago)
    ).group_by(Click.country).order_by(func.count(Click.id).desc())
    
    result = await session.execute(stmt)
    country_stats = {row[0] or "unknown": row[1] for row in result.fetchall()}
    
    # Get clicks by day (last 30 days)
    stmt = select(
        func.date(Click.clicked_at).label("date"),
        func.count(Click.id).label("count")
    ).where(
        (Click.url_id == url_record.id) &
        (Click.clicked_at >= thirty_days_ago)
    ).group_by(func.date(Click.clicked_at)).order_by(func.date(Click.clicked_at))
    
    result = await session.execute(stmt)
    daily_stats = {str(row[0]): row[1] for row in result.fetchall()}
    
    return StatsResponse(
        short_code=short_code,
        long_url=url_record.long_url,
        total_clicks=total_clicks,
        created_at=url_record.created_at,
        country_distribution=country_stats,
        daily_clicks=daily_stats
    )