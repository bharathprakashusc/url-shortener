from fastapi import APIRouter, Depends, HTTPException, status
import asyncpg

from backend.database import get_conn
from backend.models import (
    AnalyticsResponse,
    TimeSeriesPoint,
    CountryCount,
    DeviceBreakdown,
    ReferrerCount,
)

router = APIRouter(tags=["analytics"])


@router.get("/analytics/{short_code}", response_model=AnalyticsResponse)
async def get_analytics(
    short_code: str,
    conn: asyncpg.Connection = Depends(get_conn),
):
    """
    User Story 3: View Click Analytics.
    Returns total clicks, time series, countries, devices, referrers.
    No auth required — anyone with the short code can view stats.
    """
    url_row = await conn.fetchrow(
        "SELECT short_code, long_url, created_at FROM urls WHERE short_code = $1",
        short_code,
    )
    if not url_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short code not found")

    total = await conn.fetchval(
        "SELECT COUNT(*) FROM clicks WHERE short_code = $1",
        short_code,
    )

    # Hourly buckets for last 24h
    hourly_rows = await conn.fetch(
        """
        SELECT
            date_trunc('hour', clicked_at) AS bucket,
            COUNT(*) AS clicks
        FROM clicks
        WHERE short_code = $1
          AND clicked_at >= NOW() - INTERVAL '24 hours'
        GROUP BY bucket
        ORDER BY bucket ASC
        """,
        short_code,
    )

    # Daily buckets for last 30d
    daily_rows = await conn.fetch(
        """
        SELECT
            date_trunc('day', clicked_at) AS bucket,
            COUNT(*) AS clicks
        FROM clicks
        WHERE short_code = $1
          AND clicked_at >= NOW() - INTERVAL '30 days'
        GROUP BY bucket
        ORDER BY bucket ASC
        """,
        short_code,
    )

    # Top 5 countries
    country_rows = await conn.fetch(
        """
        SELECT
            COALESCE(country, 'Unknown') AS country,
            COUNT(*) AS clicks
        FROM clicks
        WHERE short_code = $1
        GROUP BY country
        ORDER BY clicks DESC
        LIMIT 5
        """,
        short_code,
    )

    # Device breakdown with percentages
    device_rows = await conn.fetch(
        """
        SELECT
            COALESCE(device_category, 'Unknown') AS device_category,
            COUNT(*) AS clicks
        FROM clicks
        WHERE short_code = $1
        GROUP BY device_category
        ORDER BY clicks DESC
        """,
        short_code,
    )

    total_for_pct = total or 1  # avoid division by zero
    device_breakdown = [
        DeviceBreakdown(
            device_category=r["device_category"],
            clicks=r["clicks"],
            percentage=round((r["clicks"] / total_for_pct) * 100, 1),
        )
        for r in device_rows
    ]

    # Top 5 referrers
    referrer_rows = await conn.fetch(
        """
        SELECT
            COALESCE(referrer_domain, 'Direct') AS referrer_domain,
            COUNT(*) AS clicks
        FROM clicks
        WHERE short_code = $1
        GROUP BY referrer_domain
        ORDER BY clicks DESC
        LIMIT 5
        """,
        short_code,
    )

    return AnalyticsResponse(
        short_code=url_row["short_code"],
        long_url=url_row["long_url"],
        created_at=url_row["created_at"],
        total_clicks=total,
        hourly_last_24h=[TimeSeriesPoint(bucket=r["bucket"], clicks=r["clicks"]) for r in hourly_rows],
        daily_last_30d=[TimeSeriesPoint(bucket=r["bucket"], clicks=r["clicks"]) for r in daily_rows],
        top_countries=[CountryCount(country=r["country"], clicks=r["clicks"]) for r in country_rows],
        device_breakdown=device_breakdown,
        top_referrers=[ReferrerCount(referrer_domain=r["referrer_domain"], clicks=r["clicks"]) for r in referrer_rows],
    )