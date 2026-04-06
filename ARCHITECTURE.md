# News Intelligence Dashboard — Architecture

## Overview

A configurable news intelligence pipeline with a FastAPI backend and React/Vite PWA frontend. Users configure feeds, filter profiles, and pipeline configs via the UI, then run pipelines to fetch, filter, score, and store articles. Reports are synthesized from stored articles via Claude.

---

## Stack

| Layer | Tech |
|-------|------|
| Backend API | FastAPI (Python) |
| Database | SQLite via SQLAlchemy 2.0 |
| LLM scoring | Anthropic Claude (claude-sonnet-4-5-20250514) |
| Semantic embeddings | OpenAI text-embedding-3-small |
| News fetching | feedparser (RSS/Google News/Nitter), tavily-python |
| Frontend | React 18 + Vite 5 + TypeScript |
| Styling | Tailwind CSS 3 |
| Charts | Recharts |
| Markdown rendering | react-markdown |
| PWA | vite-plugin-pwa |

---

## Directory Structure

```
/backend
  main.py               # FastAPI app, startup, CORS, router registration
  db.py                 # SQLAlchemy engine + SessionLocal + Base + init_db()
  models.py             # ORM models (Feed, Filter, PipelineConfig, Article, Report)
                        # + Pydantic schemas for request/response
  requirements.txt
  .env.example

  routers/
    feeds.py            # CRUD /feeds
    filters.py          # CRUD /filters
    configs.py          # CRUD /configs
    articles.py         # GET /articles (with query params) + GET /articles/stats
    pipeline.py         # POST /pipeline/{id}/run + GET /pipeline/{id}/status
    reports.py          # POST /reports/generate + GET /reports + GET /reports/{id}

  services/
    fetcher.py          # RSS, Google News RSS, Tavily, Nitter fetching
    filters.py          # Keyword filter + semantic (OpenAI embedding) filter
    scorer.py           # LLM batch scoring via Claude
    reporter.py         # Markdown report generation via Claude

/frontend
  src/
    lib/api.ts          # Typed fetch wrappers for all backend endpoints
    App.tsx             # Router + navbar
    pages/
      Dashboard.tsx     # Stats + sparklines + quick pipeline run
      Config.tsx        # Feeds / Filters / Pipelines sub-tabs
      Articles.tsx      # Filterable article list
      Reports.tsx       # Generate + view reports
    components/
      ArticleCard.tsx   # Article display with score badge + expandable reasoning
      FilterForm.tsx    # Keyword / semantic / LLM prompt form
      FeedForm.tsx      # Feed config form with type-specific fields
      PipelineRunner.tsx # Run button + live status polling
      ReportViewer.tsx  # Markdown report renderer

/legacy                 # Original scripts — read-only reference
```

---

## Database Schema

### feeds
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| name | TEXT | |
| type | TEXT | rss \| google_news \| tavily \| nitter |
| config | JSON | type-specific config fields |
| created_at | DATETIME | |

**Config shapes by type:**
- `rss`: `{url}`
- `google_news`: `{query, days?}`
- `tavily`: `{query, max_results?, days?}`
- `nitter`: `{username?}` or `{search?}`

### filters
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| name | TEXT | |
| keyword_filters | JSON | `string[]` — disjunctive |
| semantic_filters | JSON | `[{term, threshold}]` — disjunctive |
| llm_prompt | TEXT | Full prompt; articles appended as JSON |
| batch_size | INTEGER | Articles per Claude call |
| created_at | DATETIME | |

### pipeline_configs
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| name | TEXT | |
| feed_ids | JSON | `int[]` |
| filter_id | INTEGER FK | nullable; references filters.id |
| created_at | DATETIME | |

### articles
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| pipeline_config_id | INTEGER FK | |
| title | TEXT | |
| url | TEXT | unique per (pipeline_config_id, url) |
| content | TEXT | stripped HTML snippet up to 2000 chars |
| published_at | DATETIME | nullable |
| fetched_at | DATETIME | |
| score | REAL | 0.0–1.0; null if not scored |
| score_reasoning | TEXT | one-sentence explanation from LLM |
| passed_keyword | BOOLEAN | null = filter not configured |
| passed_semantic | BOOLEAN | null = filter not configured |
| passed_llm | BOOLEAN | null = no LLM prompt configured |

### reports
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| pipeline_config_id | INTEGER FK | |
| days_back | INTEGER | lookback window used |
| content | TEXT | full markdown report |
| created_at | DATETIME | |

---

## Pipeline Flow

```
POST /pipeline/{config_id}/run
  │
  ├── Load config, feeds, filter profile from DB
  ├── Build existing_urls set from articles already in DB for this config
  │
  ├── [For each feed] services/fetcher.fetch_feed()
  │     ├── rss        → feedparser → _parse_entry()
  │     ├── google_news → construct RSS URL → feedparser
  │     ├── tavily     → TavilyClient.search() (round-robin key rotation, 15s timeout)
  │     └── nitter     → feedparser (standard RSS, NITTER_URL from env)
  │
  ├── Deduplicate: skip URLs already in existing_urls
  │
  ├── [If keyword_filters configured]
  │     services/filters.apply_keyword_filter()
  │     → disjunctive: passes if ANY keyword in title+content
  │
  ├── [If semantic_filters configured, on KW-passed articles]
  │     services/filters.apply_semantic_filter()
  │     → embed articles + terms via OpenAI text-embedding-3-small
  │     → cosine similarity; passes if sim to ANY term ≥ threshold
  │
  ├── [If llm_prompt configured, on semantically-passed articles]
  │     services/scorer.score_articles()
  │     → batch through Claude with user-defined prompt
  │     → expects JSON: [{url, score (0–1), reasoning}]
  │
  └── Persist ALL fetched articles with filter results + scores
        (passed_keyword/semantic/llm = null if that filter wasn't configured)
```

Pipeline runs as a FastAPI `BackgroundTask`. Status is tracked in an in-memory dict (`pipeline_status`) and polled by the frontend every 2 seconds.

---

## Report Generation

```
POST /reports/generate
  │
  ├── Query articles for config within days_back window
  ├── Sort by score descending
  ├── Batch into groups of 20
  ├── [Per batch] services/reporter._write_section_batch()
  │     → Claude prompt: write each story as bullet with BD note + citation
  ├── services/reporter._write_summary()
  │     → Claude reads all sections, writes H1 + executive summary
  └── Save assembled markdown to reports table
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /feeds/ | List all feeds |
| POST | /feeds/ | Create feed |
| PUT | /feeds/{id} | Update feed |
| DELETE | /feeds/{id} | Delete feed |
| GET | /filters/ | List filter profiles |
| POST | /filters/ | Create filter profile |
| PUT | /filters/{id} | Update filter profile |
| DELETE | /filters/{id} | Delete filter profile |
| GET | /configs/ | List pipeline configs |
| POST | /configs/ | Create pipeline config |
| PUT | /configs/{id} | Update pipeline config |
| DELETE | /configs/{id} | Delete pipeline config |
| GET | /articles/ | List articles (config_id, min/max_score, date range, passed_only) |
| GET | /articles/stats | Dashboard stats + 7-day daily breakdown |
| POST | /pipeline/{id}/run | Trigger pipeline run (background task) |
| GET | /pipeline/{id}/status | Poll pipeline run status |
| POST | /reports/generate | Generate + save markdown report |
| GET | /reports/ | List saved reports |
| GET | /reports/{id} | Get report by ID |
| DELETE | /reports/{id} | Delete report |

---

## Running Locally

### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in API keys
uvicorn main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev   # proxies /api/* → http://localhost:8000
```

The Vite dev server proxies `/api/*` to `http://localhost:8000`, stripping the `/api` prefix.

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| ANTHROPIC_API_KEY | Yes (for scoring/reports) | Claude API key |
| OPENAI_API_KEY | Yes (for semantic filter) | OpenAI API key |
| TAVILY_API_KEY | Yes (for Tavily feeds) | Single Tavily key |
| TAVILY_API_KEYS | Optional | Comma-separated keys for round-robin |
| NITTER_URL | Optional | Nitter instance URL (no trailing slash) |
| DATABASE_URL | Optional | Defaults to `sqlite:///./news_intelligence.db` |
| SCORING_MODEL | Optional | Defaults to `claude-sonnet-4-5-20250514` |
| REPORT_MODEL | Optional | Defaults to `claude-sonnet-4-5-20250514` |

---

## Legacy Code Reuse

| Legacy file | Reused in |
|-------------|-----------|
| `collect.py` — `_parse_entry`, `_fetch_feed`, `_google_news_rss_url` | `services/fetcher.py` |
| `utils.py` — Tavily round-robin, timeout wrapper, `build_url_aliases` | `services/fetcher.py`, `services/scorer.py`, `services/reporter.py` |
| `filter.py` — keyword pre-filter, `_score_batch`, `_build_scoring_prompt` structure | `services/filters.py`, `services/scorer.py` |
| `report.py` — section batching, `_write_section_batch`, `_restore_urls` | `services/reporter.py` |
