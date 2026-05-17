# docs/requirements.md

## URL Shortener with Click Analytics — Product Requirements Document

### 1. Problem Statement

Users need a fast, simple way to shorten long URLs and track how many people click them. Existing solutions (Bitly, TinyURL) are either feature-rich but complex, or barebones but lack analytics. We're building a middle ground: **dead-simple URL shortening + essential click analytics**, focused on accuracy and speed over enterprise features.

**Target users:**
- Content creators sharing links on social media
- Marketers tracking campaign performance
- Anyone who wants to know "how many people clicked my link?"

**Success = low friction + trustworthy data.**

---

### 2. User Personas & Goals

#### Persona A: Content Creator (Sarah)
- **Goal:** Shorten a URL, share it on Twitter/TikTok, see how many clicks it got
- **Pain point:** Bitly requires account creation; TinyURL has no tracking
- **Behavior:** Creates 5–10 links per week, checks click count daily
- **Device:** Mobile-first (creates links on phone, views stats on desktop)

#### Persona B: Marketing Manager (James)
- **Goal:** Create shortened links for campaigns, track clicks by source/time, export data
- **Pain point:** Needs to prove ROI to stakeholders; current tools are unreliable or expensive
- **Behavior:** Creates 50+ links per month, builds dashboards, shares reports
- **Device:** Desktop-primary

#### Persona C: Casual User (Alex)
- **Goal:** Make a link shorter, no frills
- **Pain point:** Doesn't want to sign up or pay
- **Behavior:** Creates 1–2 links per month, never checks analytics
- **Device:** Mobile-only

---

### 3. Core Features (MVP Scope)

#### 3.1 URL Shortening
- **Create shortened URL** (no auth required)
  - Input: long URL (any valid HTTP/HTTPS)
  - Output: short code (6 alphanumeric characters, e.g., `abc123`)
  - Full short link: `https://short.link/abc123`
  - Response time: <500ms
  - Collision handling: Silent retry (transparent to user)

#### 3.2 Redirect
- **Follow shortened URL** (no auth required)
  - GET `/abc123` → 302 redirect to original URL
  - Track click (timestamp, country, device type, referrer domain)
  - Response time: <100ms (cached)
  - Fallback: If original URL not found, show 404 page (not error JSON)

#### 3.3 Click Analytics (Unauthenticated)
- **View click stats for any short link** (no auth required)
  - Endpoint: `GET /abc123/stats`
  - Returns: total clicks, clicks over time (hourly/daily), top countries, device breakdown, referrer domains
  - No login required (anyone who knows the short code can see stats)
  - Refresh rate: ~5 min delay acceptable (eventual consistency OK)

#### 3.4 Link Management (Future, not MVP)
- User accounts, link history, custom short codes, password protection — **out of scope**

---

### 4. Acceptance Criteria

#### User Story 1: Create a Shortened URL
**As a** content creator  
**I want to** paste a long URL and get a short link  
**So that** I can share it easily on social media

**Given** I'm on the homepage  
**When** I paste a URL into the input field and click "Shorten"  
**Then** I should see the short link (e.g., `https://short.link/abc123`) within 500ms  
**And** the short link should be copyable with one click  
**And** if the URL is invalid, I should see a clear error message inline

**Edge cases:**
- URL is malformed → error: "Please enter a valid URL"
- URL is extremely long (>2000 chars) → still accepted, stored as-is
- URL contains query params → preserved exactly
- Duplicate URL (already shortened) → return the same short code (idempotent)
- URL shortening service fails → user sees "Try again" message, can retry

---

#### User Story 2: Redirect to Original URL
**As a** social media user  
**I want to** click a shortened link and be taken to the original page  
**So that** I can access the content

**Given** I click or navigate to `https://short.link/abc123`  
**When** the link is valid  
**Then** I should be redirected to the original URL within 100ms  
**And** the click should be recorded (counted in analytics)

**Given** I navigate to `https://short.link/invalid`  
**When** the short code doesn't exist  
**Then** I should see a friendly 404 page (not JSON error)

**Edge cases:**
- Original URL is no longer valid/unreachable → still redirect (don't validate on click)
- User clicks the same link multiple times → each click counted separately
- Click happens from private/incognito mode → still counted
- User disables JavaScript → still works (pure HTTP redirect)

---

#### User Story 3: View Click Analytics
**As a** content creator  
**I want to** see how many people clicked my shortened link  
**So that** I know if my content resonated

**Given** I navigate to `https://short.link/abc123/stats`  
**When** the short code exists  
**Then** I should see:
- Total click count
- Chart of clicks over time (hourly for last 24h, daily for last 30d)
- Top 5 countries (by click count)
- Device breakdown (mobile/desktop/tablet %)
- Top 5 referrer domains

**Given** the short code doesn't exist  
**When** I navigate to `/abc123/stats`  
**Then** I should see a friendly 404 page

**Edge cases:**
- Link was just created (0 clicks) → show "0 clicks" and empty chart, not error
- Link is very old (6+ months) → still load stats (no expiration)
- Stats are slow to load → show skeleton/loading state
- User views stats multiple times → data is consistent (same count)

---

### 5. Non-Functional Requirements

#### 5.1 Performance
- URL creation: <500ms (p95)
- Redirect: <100ms (p95), including analytics write
- Stats page load: <2s (p95)
- Cache hit rate for redirects: >95%

#### 5.2 Reliability
- Uptime: 99.5% (4.3 hours downtime/month acceptable for MVP)
- Analytics accuracy: ±2% (eventual consistency OK; 5–10 min lag acceptable)
- Redirect must not fail if analytics DB is down (fail-safe)

#### 5.3 Scale
- Support 1M shortened URLs created per month
- Support 100M clicks per month (average 3k clicks/sec, peak 10k clicks/sec)
- Data retention: Keep analytics for 2 years minimum

#### 5.4 Security
- HTTPS only (redirect and API)
- Rate limiting: 100 requests/min per IP for creation; 1000 requests/min for redirect
- No authentication required for MVP (stats are public)
- Input validation: Reject URLs with obvious malicious intent (e.g., `javascript:`, `data:`)
- No logging of raw IP addresses; hash to country only

#### 5.5 Privacy & Compliance
- No PII collection beyond timestamp, country, device type, referrer domain
- IP addresses hashed and discarded after analytics write
- Privacy policy published (links to policy on homepage and `/stats` page)
- GDPR-compliant: No user tracking without consent; no cookies except session (if added later)

#### 5.6 Accessibility
- Homepage is WCAG 2.1 AA compliant
- Stats page is keyboard-navigable
- Charts have alt text and data table fallback

---

### 6. Success Metrics

| Metric | Target | Rationale |
|--------|--------|-----------|
| URL creation latency (p95) | <500ms | Acceptable for user-facing action |
| Redirect latency (p95) | <100ms | Competitive with Bitly/TinyURL |
| Cache hit rate | >95% | Reduces DB load; improves redirect speed |
| Uptime | 99.5% | Acceptable for free/MVP service |
| Click analytics lag | <5 min | Users don't need real-time;