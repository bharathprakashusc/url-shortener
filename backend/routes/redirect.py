from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging
import asyncio

from backend.database import get_session
from backend.models import URL, Click
from backend.utils.rate_limit import check_rate_limit
from backend.utils.geoip import get_country_from_ip
from backend.utils.analytics_queue import enqueue_click

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/{short_code}")
async def redirect(
    short_code: str,
    request: Request,
    session: AsyncSession = Depends(get_session)
):
    """
    Redirect to the long URL.
    
    Uses 302 (temporary) redirect to ensure every click hits the server for analytics.
    Analytics write is queued asynchronously and does NOT block the redirect response.
    Rate limited to 1000 req/min per IP.
    """
    client_ip = request.client.host
    
    # Check rate limit (1000 req/min for redirects)
    await check_rate_limit(client_ip, "redirect", limit=1000, window=60)
    
    # Look up short code
    stmt = select(URL).where(URL.short_code == short_code)
    result = await session.execute(stmt)
    url_record = result.scalar_one_or_none()
    
    if not url_record:
        raise HTTPException(status_code=404, detail="Short URL not found")
    
    # Queue analytics write asynchronously (does not block redirect)
    # This uses asyncio.create_task to fire-and-forget, avoiding event loop starvation
    asyncio.create_task(
        enqueue_click(
            url_id=url_record.id,
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            session=session
        )
    )
    
    # Return 302 redirect (temporary, not cached by browsers/CDNs)
    # This ensures every click hits the server for accurate analytics
    return RedirectResponse(url=url_record.long_url, status_code=302)