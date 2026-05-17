from fastapi import APIRouter, Depends, Request, BackgroundTasks
from fastapi.responses import RedirectResponse, HTMLResponse
import asyncpg

from backend.database import get_conn
from backend.cache import get_cached_url, set_cached_url
from backend.analytics import record_click

router = APIRouter(tags=["redirect"])

_404_HTML = """
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Link Not Found</title></head>
<body style="font-family:sans-serif;text-align:center;padding:4rem">
  <h1>404 — Link Not Found</h1>
  <p>This short link doesn't exist or has been removed.</p>
  <a href="/">Create a new short link</a>
</body>
</html>
"""


@router.get("/{short_code}")
async def redirect(
    short_code: str,
    request: Request,
    background_tasks: BackgroundTasks,
    conn: asyncpg.Connection = Depends(get_conn),
):
    """
    User Story 2: Redirect to Original URL.
    Cache-first lookup. Analytics write is a background task — never blocks redirect.
    Sam's AC: redirect within 100ms; friendly 404 if not found.
    """
    # Skip API routes that might match the pattern
    if short_code in ("api", "docs", "openapi.json", "redoc"):
        return HTMLResponse(_404_HTML, status_code=404)

    # Cache-first
    long_url = await get_cached_url(short_code)

    if long_url is None:
        row = await conn.fetchrow(
            "SELECT long_url FROM urls WHERE short_code = $1",
            short_code,
        )
        if not row:
            return HTMLResponse(_404_HTML, status_code=404)
        long_url = row["long_url"]
        await set_cached_url(short_code, long_url)

    # Fire analytics write after response — never blocks redirect
    # Architecture decision: BackgroundTasks per Leo's spec
    background_tasks.add_task(record_click, short_code, request)

    return RedirectResponse(url=long_url, status_code=302)