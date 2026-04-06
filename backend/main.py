import logging
import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# Validate optional env vars at startup
if not os.getenv("NITTER_URL"):
    logger.warning("NITTER_URL not set — Nitter feeds will be skipped if configured")
if not os.getenv("ANTHROPIC_API_KEY"):
    logger.warning("ANTHROPIC_API_KEY not set — LLM scoring and report generation will fail")
if not os.getenv("OPENAI_API_KEY"):
    logger.warning("OPENAI_API_KEY not set — semantic filtering will be skipped")

app = FastAPI(title="News Intelligence API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    logger.info("Database initialised")

    # Warn if Nitter feeds exist but NITTER_URL is unset
    if not os.getenv("NITTER_URL"):
        from db import SessionLocal
        from models import Feed
        db = SessionLocal()
        try:
            nitter_count = db.query(Feed).filter(Feed.type == "nitter").count()
            if nitter_count:
                logger.warning(
                    f"{nitter_count} Nitter feed(s) configured but NITTER_URL is not set"
                )
        finally:
            db.close()


from routers import feeds, filters, configs, articles, pipeline, reports, generate

app.include_router(feeds.router)
app.include_router(filters.router)
app.include_router(configs.router)
app.include_router(articles.router)
app.include_router(pipeline.router)
app.include_router(reports.router)
app.include_router(generate.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "News Intelligence API", "version": "1.0.0"}
