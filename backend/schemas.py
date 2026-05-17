from pydantic import BaseModel, HttpUrl
from datetime import datetime
from typing import Dict, Optional

class ShortenRequest(BaseModel):
    url: HttpUrl

class ShortenResponse(BaseModel):
    short_code: str
    short_url: str
    stats_secret: str

class ClickStats(BaseModel):
    country: Optional[str]
    count: int

class StatsResponse(BaseModel):
    short_code: str
    long_url: str
    total_clicks: int
    created_at: datetime
    country_distribution: Dict[str, int]
    daily_clicks: Dict[str, int]