# Architecture Document — URL Shortener with Click Analytics

## System Overview

A full-stack URL shortener with click analytics. Users submit long URLs, receive short codes, and can view per-link click analytics (timestamp, country, device category, referrer domain). The system prioritizes redirect speed above all else — analytics must never block a redirect.

---

## 1. Technology Stack

### Backend: Python + FastAPI

**Decision:** FastAPI over Flask, Django, or Express.

**Context:** We need async request handling (redirect path must not block on analytics writes), automatic OpenAPI docs (useful for frontend integration), and type safety via Pydantic. Flask is synchronous by default and requires bolted-on async. Django is overbuilt for this scope. Node/Express is viable but the team context (Python research, Python tooling) favors Python.

**Consequence:** Requires understanding of Python async/await. ASGI server (Uvicorn) required — not WSGI.

---

### Database: PostgreSQL

**Decision:** PostgreSQL for both URL mappings and click analytics.

**Context:** Research confirms PostgreSQL handles <100M clicks/month without issue when partitioned. We have relational data (urls table, clicks table with FK). MongoDB's flexibility buys us nothing here — schema is well-defined and stable. SQLite is ruled out: no concurrent write safety for production, no partitioning support.

**Consequence:** Schema migrations required for structural changes. Acceptable — Alembic handles this. If click volume exceeds 100M/month, TimescaleDB extension can be added to the same PostgreSQL instance without application changes.

---

### Cache: Redis

**Decision:** Redis for `short_code → long_url` lookup cache.

**Context:** Research confirms URL shorteners are 99%+ read workloads. Every redirect hits the lookup path. Without a cache, every redirect is a DB round-trip (50–200ms). Redis brings this to <5ms. Short codes are immutable once created — cache invalidation is trivial (no invalidation needed; TTL of 24h is sufficient).

**Consequence:** Redis is a required infrastructure dependency. Local dev uses Redis via Docker. Cache miss falls through to PostgreSQL — this is the correct failure mode.

---

### Analytics Write Pattern: Synchronous with Failure Isolation

**Decision:** Synchronous analytics write on redirect, with exception isolation (fail open).

**Context:** Research presents async queue (Kafka/RabbitMQ) as the production-grade option. For this MVP scope, introducing a message broker adds: broker infrastructure, consumer service, duplicate detection logic, and eventual consistency handling in the UI. The synchronous approach with `try/except` isolation achieves the same safety guarantee for MVP traffic: if the analytics write fails, the redirect still completes. The analytics write is a single INSERT — at MVP scale this is <10ms.

**Consequence:** Analytics writes are synchronous but non-blocking to the user (redirect fires before analytics write completes via background task). If analytics volume becomes a bottleneck, the background task pattern is already in place — swap the DB write for a queue publish without changing the redirect handler signature. This is the explicit upgrade path.

**Implementation note:** FastAPI `BackgroundTasks` handles this — redirect response is returned immediately, analytics INSERT runs after response is sent.

---

### Frontend: React + Vite + TypeScript

**Decision:** React with Vite bundler and TypeScript.

**Context:** The analytics dashboard requires reactive state (click counts update, charts render). Vanilla JS becomes unmaintainable at this component complexity. React is the lowest-risk choice for a dashboard UI — ecosystem is mature, hiring pool is large, component libraries are abundant. Vite over Create React App: CRA is deprecated upstream. Next.js is overbuilt — we have no SSR requirement; all pages are client-rendered after auth.

**Consequence:** Node.js required in dev environment for build tooling only. Production build is static files served by the backend or a static host.

---

### Short Code Generation: Random Alphanumeric (6 characters)

**Decision:** Random 6-character alphanumeric string (Base62: a-z, A-Z, 0-9).

**Context:** Research analysis is clear. Sequential IDs expose creation order and enumerate the URL space. Cryptographic hashes (MD5/SHA-1) are deprecated for new systems. Random Base62 with collision retry is the modern standard. 6 characters = 62^6 = ~56 billion possible codes. At 1M URLs, collision probability is negligible. Retry on collision is the correct handling strategy.

**Consequence:** Collision detection required on INSERT (unique constraint on `short_code` column, catch IntegrityError, retry with new code). Maximum 3 retries before returning 500 — this will never trigger at MVP scale.

---

### Privacy: Minimal Data Collection

**Decision:** Store country (from GeoIP), device category, referrer domain. Do not store raw IP addresses.

**Context:** Research is explicit — raw IP is GDPR-classified personal data. We have no consent mechanism in MVP scope. GeoIP lookup maps IP → country, then IP is discarded. User agent is parsed to device category (mobile/desktop/tablet) and browser family only — full UA string discarded.

**Consequence:** GeoIP library required (`geoip2` + MaxMind GeoLite2 database). This is a free, offline lookup — no external API call on the redirect path. MaxMind DB file must be included in deployment or fetched at container startup.

---

## 2. System Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLIENT BROWSER                          │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │              React Frontend (Vite + TS)                 │   │
│   │                                                         │   │
│   │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │   │
│   │  │  URL Submit  │  │  Link List   │  │  Analytics   │  │   │
│   │  │    Form      │  │  Dashboard   │  │  Detail View │  │   │
│   │  └──────────────┘  └──────────────┘  └──────────────┘  │   │
│   └─────────────────────────────────────────────────────────┘   │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP (REST API + Redirect)
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend (Uvicorn)                     │
│                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌───────────────┐   │
│  │  URL Router     │  │  Analytics      │  │  Redirect     │   │
│  │  POST /shorten  │  │  Router         │  │  Router       │   │
│  │  GET /urls      │  │  GET /analytics │  │  GET /{code}  │   │
│  └────────┬────────┘  └────────┬────────┘  └──────┬────────┘   │
│           │                    │                   │            │
│  ┌────────▼────────────────────▼───────────────────▼────────┐   │
│  │                     Service Layer                         │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │   │
│  │  │  URL Service │  │ Analytics    │  │  GeoIP       │   │   │
│  │  │  (CRUD +     │  │ Service      │  │  Service     │   │   │
│  │  │   codegen)   │  │ (aggregates) │  │  (IP→country)│   │   │
│  │  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘   │   │
│  └─────────┼─────────────────┼─────────────────┼───────────┘   │
│            │                 │                 │                │
│  ┌─────────▼─────────┐  ┌────▼────────────