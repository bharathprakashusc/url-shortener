"""
Analytics event tracking and metrics computation.

Core principle: Analytics must never block the redirect path.
All analytics writes are async and use connection pooling.
GeoIP lookups are cached in Redis to avoid repeated disk I/O.
"""

import asyncio
import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from enum import Enum

import asyncpg
import aioredis
from geoip2.database import Reader

logger = logging.getLogger(__name__)

# ============================================================================
# EVENT TAXONOMY
# ============================================================================

class EventType(str, Enum):
    """Enumeration of all tracked events."""
    LINK_CREATED = "link_created"
    LINK_CLICKED = "link_clicked"
    LINK_STATS_VIEWED = "link_stats_viewed"


# ============================================================================
# EVENT SCHEMA & PROPERTIES
# ============================================================================

class LinkCreatedEvent:
    """
    Event: User creates a shortened link.
    
    Fired: POST /shorten (server-side, synchronous)
    Properties:
      - user_id: str (UUID of authenticated user, or "anonymous" if public)
      - short_code: str (6-char alphanumeric, e.g. "abc123")
      - long_url: str (original URL, up to 2048 chars)
      - long_url_hash: str (SHA-256 hash of long_url for deduplication lookup)
      - is_duplicate: bool (true if long_url_hash already exists in DB)
      - created_at: ISO8601 timestamp
    """
    event_type = EventType.LINK_CREATED
    
    def __init__(
        self,
        user_id: str,
        short_code: str,
        long_url: str,
        long_url_hash: str,
        is_duplicate: bool,
        created_at: Optional[str] = None,
    ):
        self.user_id = user_id
        self.short_code = short_code
        self.long_url = long_url
        self.long_url_hash = long_url_hash
        self.is_duplicate = is_duplicate
        self.created_at = created_at or datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type.value,
            "user_id": self.user_id,
            "short_code": self.short_code,
            "long_url": self.long_url,
            "long_url_hash": self.long_url_hash,
            "is_duplicate": self.is_duplicate,
            "created_at": self.created_at,
        }


class LinkClickedEvent:
    """
    Event: User clicks a shortened link and is redirected.
    
    Fired: GET /{short_code} (server-side, async background task)
    Properties:
      - short_code: str (6-char alphanumeric)
      - user_agent: str (HTTP User-Agent header, e.g. "Mozilla/5.0...")
      - referrer: str (HTTP Referer header, or "direct" if absent)
      - ip_address: str (client IP, e.g. "203.0.113.42")
      - country_code: str (ISO 3166-1 alpha-2, e.g. "US", from GeoIP lookup)
      - timestamp: ISO8601 timestamp (when redirect occurred)
    
    Note: GeoIP lookup is cached in Redis (TTL 1 hour) to avoid repeated
    disk I/O on the redirect path. Cache misses fall back to synchronous
    lookup with error handling (log and continue without country_code).
    """
    event_type = EventType.LINK_CLICKED
    
    def __init__(
        self,
        short_code: str,
        user_agent: str,
        referrer: str,
        ip_address: str,
        country_code: Optional[str] = None,
        timestamp: Optional[str] = None,
    ):
        self.short_code = short_code
        self.user_agent = user_agent
        self.referrer = referrer
        self.ip_address = ip_address
        self.country_code = country_code
        self.timestamp = timestamp or datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type.value,
            "short_code": self.short_code,
            "user_agent": self.user_agent,
            "referrer": self.referrer,
            "ip_address": self.ip_address,
            "country_code": self.country_code,
            "timestamp": self.timestamp,
        }


class LinkStatsViewedEvent:
    """
    Event: User views stats for a shortened link.
    
    Fired: GET /{short_code}/stats (server-side, synchronous)
    Properties:
      - short_code: str (6-char alphanumeric)
      - user_id: str (UUID of authenticated user viewing stats)
      - viewed_at: ISO8601 timestamp
    """
    event_type = EventType.LINK_STATS_VIEWED
    
    def __init__(
        self,
        short_code: str,
        user_id: str,
        viewed_at: Optional[str] = None,
    ):
        self.short_code = short_code
        self.user_id = user_id
        self.viewed_at = viewed_at or datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type.value,
            "short_code": self.short_code,
            "user_id": self.user_id,
            "viewed_at": self.viewed_at,
        }


# ============================================================================
# ANALYTICS WRITER (Async, Non-Blocking)
# ============================================================================

class AnalyticsWriter:
    """
    Async analytics event writer.
    
    Design principle: Never block the request path.
    - Uses asyncpg for non-blocking DB writes
    - Caches GeoIP lookups in Redis (1-hour TTL)
    - Handles cache and DB failures gracefully (log and continue)
    - Designed for high concurrency (10k clicks/sec peak)
    """
    
    def __init__(
        self,
        db_pool: asyncpg.Pool,
        redis_client: aioredis.Redis,
        geoip_reader: Optional[Reader] = None,
    ):
        self.db_pool = db_pool
        self.redis_client = redis_client
        self.geoip_reader = geoip_reader
    
    async def write_event(self, event: Any) -> bool:
        """
        Write a single event to the analytics table.
        
        Returns True if write succeeded, False if failed (logged but not raised).
        Failures do not propagate to the caller — analytics must never block.
        """
        try:
            event_dict = event.to_dict()
            async with self.db_pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO analytics_events
                    (event_type, event_data, created_at)
                    VALUES ($1, $2, $3)
                    """,
                    event.event_type.value,
                    json.dumps(event_dict),
                    datetime.utcnow(),
                )
            return True
        except Exception as e:
            logger.error(
                f"Analytics write failed for event {event.event_type.value}: {e}",
                exc_info=True,
            )
            return False
    
    async def enrich_click_event(self, event: LinkClickedEvent) -> LinkClickedEvent:
        """
        Enrich a click event with GeoIP data.
        
        Strategy:
        1. Check Redis cache for IP → country_code (TTL 1 hour)
        2. If miss, perform GeoIP lookup (file-based, in-memory)
        3. Cache result in Redis
        4. On any error, log and return event without country_code
        
        This avoids repeated GeoIP lookups for the same IP at high throughput.
        """
        if not self.geoip_reader:
            return event
        
        try:
            # Try Redis cache first
            cache_key = f"geoip:{event.ip_address}"
            cached_country = await self.redis_client.get(cache_key)
            
            if cached_country:
                event.country_code = cached_country.decode("utf-8")
                return event
            
            # Cache miss: perform GeoIP lookup
            try:
                response = self.geoip_reader.country(event.ip_address)
                country_code = response.country.iso_code
                
                # Cache for 1 hour
                await self.redis_client.setex(
                    cache_key,
                    3600,
                    country_code,
                )
                event.country_code = country_code
            except Exception as geoip_err:
                logger.warning(
                    f"GeoIP lookup failed for IP {event.ip_address}: {geoip_err}"
                )
                # Continue without country_code
        
        except Exception as cache_err:
            logger.warning(f"Redis cache error during GeoIP enrichment: {cache_err}")
            # Continue without country_code
        
        return event


# ============================================================================
# METRICS COMPUTATION (SQL Queries)
# ============================================================================

class AnalyticsQueries:
    """
    SQL queries for computing key metrics from the analytics event stream.
    
    All queries assume:
    - Table: analytics_events (event_type, event_data JSONB, created_at)
    - Indexes: (event_type, created_at) for fast filtering
    - Async execution via asyncpg
    """
    
    @staticmethod
    async def get_click_count(
        db_pool: asyncpg.Pool,
        short_code: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> int:
        """
        Count total clicks for a short code in a date range.
        
        Args:
            short_code: 6-char code to query
            start_date: ISO8601 or None (all time)
            end_date: ISO8601 or None (all time)
        
        Returns: Integer click count
        """
        query = """
        SELECT COUNT(*) as click_count
        FROM analytics_events
        WHERE event_type = 'link_clicked'
          AND event_data->>'short_code' = $1
        """
        params = [short_code]
        
        if start_date:
            query += " AND created_at >= $2"
            params.append(start_date)
        
        if end_date:
            query += f" AND created_at < ${len(params) + 1}"
            params.append(end_date)
        
        async with db_pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
        
        return result or 0
    
    @staticmethod
    async def get_clicks_by_country(
        db_pool: asyncpg.Pool,
        short_code: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, int]:
        """
        Break down clicks by country (ISO 3166-1 alpha-2 code).
        
        Returns: Dict of {country_code: click_count}
        """
        query = """
        SELECT event_data->>'country_code' as country_code, COUNT(*) as count
        FROM analytics_events
        WHERE event_type = 'link_clicked'
          AND event_data->>'short_code' = $1
        """
        params = [short_code]
        
        if start_date:
            query += " AND created_at >= $2"
            params.append(start_date)
        
        if end_date:
            query += f" AND created_at < ${len(params) + 1}"
            params.append(end_date)
        
        query += " GROUP BY country_code ORDER BY count DESC"
        
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
        
        return {row["country_code"]: row["count"] for row in rows if row["country_code"]}
    
    @staticmethod
    async def get_clicks_by_referrer(
        db_pool: asyncpg.Pool,
        short_code: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 10,
    ) -> Dict[str, int]:
        """
        Break down clicks by referrer (HTTP Referer header).
        
        Returns: Dict of {referrer: click_count}, top N by count
        """
        query = """
        SELECT event_data->>'referrer' as referrer, COUNT(*) as count
        FROM analytics_events
        WHERE event_type = 'link_clicked'
          AND event_data->>'short_code' = $1
        """
        params = [short_code]
        
        if start_date:
            query += " AND created_at >= $2"
            params.append(start_date)
        
        if end_date:
            query += f" AND created_at < ${len(params) + 1}"
            params.append(end_date)
        
        query += f" GROUP BY referrer ORDER BY count DESC LIMIT {limit}"
        
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
        
        return {row["referrer"]: row["count"] for row in rows}
    
    @staticmethod
    async def get_clicks_over_time(
        db_pool: asyncpg.Pool,
        short_code: str,
        bucket_interval: str = "1 hour",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, int]:
        """
        Aggregate clicks into time buckets (hourly, daily, etc.).
        
        Args:
            bucket_interval: PostgreSQL interval (e.g. '1 hour', '1 day')
            start_date, end_date: ISO8601 or None
        
        Returns: Dict of {timestamp: click_count}
        """
        query = f"""
        SELECT DATE_TRUNC('{bucket_interval}', created_at) as bucket, COUNT(*) as count
        FROM analytics_events
        WHERE event_type = 'link_clicked'
          AND event_data->>'short_code' = $1
        """
        params = [short_code]
        
        if start_date:
            query += " AND created_at >= $2"
            params.append(start_date)
        
        if end_date:
            query += f" AND created_at < ${len(params) + 1}"
            params.append(end_date)
        
        query += " GROUP BY bucket ORDER BY bucket ASC"
        
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
        
        return {row["bucket