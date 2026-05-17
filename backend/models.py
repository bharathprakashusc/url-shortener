from pydantic import BaseModel, HttpUrl, field_validator
from datetime import datetime
from typing import Optional


class ShortenRequest(BaseModel):
    long_url: str

    @field_validator("long_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("URL cannot be empty")
        # Block dangerous schemes — Sam's AC: "Reject URLs with obvious malicious intent"
        lower = v.lower()
        for scheme in ("javascript:", "data:", "vbscript:", "file:"):
            if lower.startswith(scheme):
                raise ValueError(f"URL scheme not allowed")
        if not (lower.startswith("http://") or lower.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        if len(v) > 8192:
            raise ValueError("URL exceeds maximum length")
        return v


class ShortenResponse(BaseModel):
    short_code: str
    short_url: str
    long_url: str
    created_at: datetime


class ClickRecord(BaseModel):
    short_code: str
    clicked_at: datetime
    country: Optional[str]
    device_category: Optional[str]
    browser_family: Optional[str]
    referrer_domain: Optional[str]


# Analytics response shapes

class TimeSeriesPoint(BaseModel):
    bucket: datetime
    clicks: int


class CountryCount(BaseModel):
    country: str
    clicks: int


class DeviceBreakdown(BaseModel):
    device_category: str
    clicks: int
    percentage: float


class ReferrerCount(BaseModel):
    referrer_domain: str
    clicks: int


class AnalyticsResponse(BaseModel):
    short_code: str
    long_url: str
    created_at: datetime
    total_clicks: int
    hourly_last_24h: list[TimeSeriesPoint]
    daily_last_30d: list[TimeSeriesPoint]
    top_countries: list[CountryCount]
    device_breakdown: list[DeviceBreakdown]
    top_referrers: list[ReferrerCount]