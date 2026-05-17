# URL Shortener with Click Analytics

A full-stack URL shortening service with per-link click analytics. Users submit long URLs, receive a short code and a private stats token, and can view click analytics (total clicks, time series, country breakdown, device type, referrer domain) without authentication — provided they have the stats token.

---

## Tech Stack

| Layer | Technology | Version |
|---|---|---|
| Backend | Python + FastAPI | 3.11 / 0.111+ |
| ASGI Server | Uvicorn | 0.29+ |
| Database | PostgreSQL | 15+ |
| Async DB Driver | asyncpg | 0.29+ |
| ORM / Query | SQLAlchemy (async) | 2.0+ |
| Migrations | Alembic | 1.13+ |
| Cache | Redis | 7+ |
| Rate Limiting | slowapi (Redis-backed) | 0.1.9+ |
| GeoIP | geoip2 + MaxMind GeoLite2 | 4.x |
| Frontend | React + Vite + TypeScript | React 18 / Vite 5 |
| HTTP Client | Axios | 1.x |
| Charts | Recharts | 2.x |
| Containerization | Docker + Docker Compose | — |

---

## Architecture Summary

```
Browser
  └── React SPA (Vite + TypeScript)
        ├── POST /api/shorten          → create short URL
        ├── GET  /api/stats/{token}    → view analytics (stats token required)
        └── GET  /{code}               → redirect (302) + async analytics write

FastAPI Backend (Uvicorn, async)
  ├── Redirect router  → Redis lookup → PostgreSQL fallback → 302
  │                       └── BackgroundTask: async INSERT to clicks table
  │                                           (GeoIP lookup cached in Redis)
  ├── URL router       → SHA-256 dedup check → INSERT urls → return code + token
  └── Analytics router → aggregate queries on clicks table

PostgreSQL 15
  ├── urls table       (short_code, long_url_hash, long_url, stats_token, created_at)
  └── clicks table     (partitioned by RANGE on clicked_at, monthly partitions)
      Partitions created at application startup for current + next 3 months.

Redis 7 (allkeys-lru eviction)
  ├── short_code → long_url   (TTL 24h, redirect cache)
  ├── ip_hash   → country     (TTL 1h, GeoIP cache)
  └── rate limit counters     (slowapi, per-IP sliding window)
```

**Key design decisions:**
- **302 redirect** (not 301): every click must reach the server for analytics recording. Browser-cached 301s would silently drop click events.
- **Stats token**: generated at creation time (UUID4), separate from the short code. Required to view analytics. Prevents enumeration of click data for links you did not create.
- **Synchronous analytics via FastAPI BackgroundTasks + asyncpg**: redirect response is returned immediately; analytics INSERT runs after response is sent using the async SQLAlchemy engine. No event loop blocking.
- **GeoIP cached in Redis**: IP→country lookups are cached for 1 hour to avoid repeated file reads at high throughput.
- **SHA-256 deduplication**: `long_url` is hashed (SHA-256) for deduplication lookups. The hash column is indexed, not the raw URL string.
- **Clicks table partitioned from creation**: PostgreSQL range partitioning by month, created at startup. Cannot be added retroactively — must be correct from day one.
- **Honest scale claim**: MVP synchronous architecture supports ~500 clicks/sec sustained. The async queue upgrade path (Kafka/RabbitMQ) is documented but not implemented in MVP.

---

## Project Structure

```
url-shortener/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, lifespan
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── database.py              # Async SQLAlchemy engine + session
│   │   ├── redis_client.py          # Redis connection pool
│   │   ├── models/
│   │   │   ├── url.py               # URL ORM model
│   │   │   └── click.py             # Click ORM model (partitioned)
│   │   ├── routers/
│   │   │   ├── shorten.py           # POST /api/shorten
│   │   │   ├── redirect.py          # GET /{code}
│   │   │   └── analytics.py         # GET /api/stats/{token}
│   │   ├── services/
│   │   │   ├── url_service.py       # Code generation, dedup, CRUD
│   │   │   ├── analytics_service.py # Aggregate queries
│   │   │   └── geoip_service.py     # IP → country (Redis-cached)
│   │   └── schemas/
│   │       ├── url.py               # Pydantic request/response models
│   │       └── analytics.py         # Analytics response models
│   ├── migrations/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_initial.py      # urls + partitioned clicks tables
│   ├── alembic.ini
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── ShortenForm.tsx      # URL input + result display
│   │   │   ├── StatsView.tsx        # Analytics dashboard
│   │   │   ├── ClicksChart.tsx      # Recharts time series
│   │   │   └── BreakdownTable.tsx   # Country/device/referrer tables
│   │   ├── api/
│   │   │   └── client.ts            # Axios instance + typed API calls
│   │   └── types/
│   │       └── index.ts             # Shared TypeScript types
│   ├── index.html
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Prerequisites

- Docker 24+ and Docker Compose v2
- OR: Python 3.11+, Node.js 20+, PostgreSQL 15+, Redis 7+

### MaxM