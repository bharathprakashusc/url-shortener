import os
from fastapi import APIRouter, Depends, HTTPException, status
import asyncpg

from backend.database import get_conn
from backend.models import ShortenRequest, ShortenResponse
from backend.codegen import generate_short_code

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")

router = APIRouter(tags=["urls"])


@router.post("/shorten", response_model=ShortenResponse, status_code=status.HTTP_201_CREATED)
async def shorten_url(
    body: ShortenRequest,
    conn: asyncpg.Connection = Depends(get_conn),
):
    """
    User Story 1: Create a Shortened URL.
    Idempotent: same long_url returns the same short_code.
    """
    # Idempotency check — Sam's AC: "Duplicate URL → return the same short code"
    existing = await conn.fetchrow(
        "SELECT short_code, long_url, created_at FROM urls WHERE long_url = $1",
        body.long_url,
    )
    if existing:
        return ShortenResponse(
            short_code=existing["short_code"],
            short_url=f"{BASE_URL}/{existing['short_code']}",
            long_url=existing["long_url"],
            created_at=existing["created_at"],
        )

    # Collision-safe insert with up to 3 retries
    for attempt in range(3):
        code = generate_short_code()
        try:
            row = await conn.fetchrow(
                """
                INSERT INTO urls (short_code, long_url)
                VALUES ($1, $2)
                RETURNING short_code, long_url, created_at
                """,
                code,
                body.long_url,
            )
            return ShortenResponse(
                short_code=row["short_code"],
                short_url=f"{BASE_URL}/{row['short_code']}",
                long_url=row["long_url"],
                created_at=row["created_at"],
            )
        except asyncpg.UniqueViolationError:
            if attempt == 2:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to generate unique short code. Please retry.",
                )
            continue