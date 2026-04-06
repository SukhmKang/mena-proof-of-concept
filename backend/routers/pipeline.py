"""
Pipeline runner — fetches, filters, scores, and persists articles for a config.
"""

import logging
from datetime import datetime, timezone
from typing import Dict

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db import SessionLocal, get_db
from models import Article, Feed, Filter, PipelineConfig

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pipeline", tags=["pipeline"])

# In-memory status store (fine for a local single-process server)
_status: Dict[int, dict] = {}


def _run_pipeline(config_id: int) -> None:
    """Background task: run the full pipeline for a given config."""
    db = SessionLocal()
    try:
        _status[config_id] = {
            "status": "running",
            "message": "Starting pipeline…",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "finished_at": None,
            "articles_added": 0,
            "error": None,
        }

        cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
        if not cfg:
            raise ValueError(f"Pipeline config {config_id} not found")

        feed_rows = (
            db.query(Feed)
            .filter(Feed.id.in_(cfg.feed_ids or []))
            .all()
        )
        filter_row = (
            db.query(Filter).filter(Filter.id == cfg.filter_id).first()
            if cfg.filter_id else None
        )

        # 1. Fetch from all feeds — deduplicate by URL already in DB for this config
        existing_urls = {
            a.url
            for a in db.query(Article.url)
            .filter(Article.pipeline_config_id == config_id)
            .all()
        }

        from services.fetcher import fetch_feed

        raw_articles = []
        for feed in feed_rows:
            _status[config_id]["message"] = f"Fetching feed: {feed.name}"
            fetched = fetch_feed(
                {"type": feed.type, "name": feed.name, "config": feed.config or {}},
                existing_urls,
            )
            raw_articles.extend(fetched)

        logger.info(f"Pipeline {config_id}: {len(raw_articles)} new articles fetched")
        _status[config_id]["message"] = f"Fetched {len(raw_articles)} new articles"

        if not raw_articles:
            _status[config_id]["status"] = "done"
            _status[config_id]["message"] = "No new articles found"
            _status[config_id]["finished_at"] = datetime.now(timezone.utc).isoformat()
            return

        # 2 & 3. Apply filters (only if a filter profile is configured)
        articles = raw_articles
        keyword_results: Dict[str, bool] = {}
        semantic_results: Dict[str, bool] = {}

        if filter_row:
            keywords = filter_row.keyword_filters or []
            semantic_filters = filter_row.semantic_filters or []
            llm_prompt = filter_row.llm_prompt or ""
            batch_size = filter_row.batch_size or 10

            # Keyword filter
            if keywords and filter_row.keyword_enabled:
                _status[config_id]["message"] = "Applying keyword filter…"
                from services.filters import apply_keyword_filter
                passed_kw, failed_kw = apply_keyword_filter(articles, keywords)
                for a in passed_kw:
                    keyword_results[a["url"]] = True
                for a in failed_kw:
                    keyword_results[a["url"]] = False
                # Only semantically/LLM-filter articles that passed keyword filter
                articles = passed_kw

            # Semantic filter
            if semantic_filters and filter_row.semantic_enabled and articles:
                _status[config_id]["message"] = "Applying semantic filter…"
                from services.filters import apply_semantic_filter
                passed_sem, failed_sem = apply_semantic_filter(articles, semantic_filters)
                for a in passed_sem:
                    semantic_results[a["url"]] = True
                for a in failed_sem:
                    semantic_results[a["url"]] = False
                articles = passed_sem

            # LLM scoring
            if llm_prompt and articles:
                _status[config_id]["message"] = f"LLM scoring {len(articles)} articles…"
                from services.scorer import score_articles
                articles = score_articles(articles, llm_prompt, batch_size, tags=filter_row.tags or [])

        # 4. Persist all raw articles with their filter results
        added = 0
        for a in raw_articles:
            url = a["url"]
            pub_at = a.get("published_at")
            if pub_at and pub_at.tzinfo is not None:
                # SQLite stores naive datetimes; strip tzinfo
                pub_at = pub_at.replace(tzinfo=None)

            # Find scored version if it went through LLM
            scored = next((x for x in articles if x["url"] == url), None)

            article = Article(
                pipeline_config_id=config_id,
                title=a.get("title", ""),
                url=url,
                content=a.get("content", ""),
                published_at=pub_at,
                fetched_at=datetime.utcnow(),
                score=scored.get("score") if scored else None,
                score_reasoning=scored.get("score_reasoning", "") if scored else "",
                passed_keyword=keyword_results.get(url),
                passed_semantic=semantic_results.get(url),
                passed_llm=scored.get("passed_llm") if scored else None,
                article_tags=scored.get("article_tags", []) if scored else [],
            )
            db.add(article)
            try:
                db.flush()
                added += 1
            except IntegrityError:
                db.rollback()  # URL already exists for this config — skip

        db.commit()
        logger.info(f"Pipeline {config_id}: {added} articles saved to DB")

        _status[config_id].update(
            status="done",
            message=f"Complete — {added} articles added",
            articles_added=added,
            finished_at=datetime.now(timezone.utc).isoformat(),
        )

    except Exception as e:
        logger.exception(f"Pipeline {config_id} failed: {e}")
        db.rollback()
        _status[config_id].update(
            status="error",
            message=str(e),
            error=str(e),
            finished_at=datetime.now(timezone.utc).isoformat(),
        )
    finally:
        db.close()


@router.post("/{config_id}/run")
def run_pipeline(
    config_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")

    current = _status.get(config_id, {})
    if current.get("status") == "running":
        return {"detail": "Pipeline already running", **current}

    background_tasks.add_task(_run_pipeline, config_id)
    return {"detail": "Pipeline started", "config_id": config_id}


@router.post("/{config_id}/reprocess")
def reprocess_pipeline(
    config_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Re-apply current filter settings and re-score all existing articles for this config."""
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")

    current = _status.get(config_id, {})
    if current.get("status") == "running":
        return {"detail": "Pipeline already running", **current}

    background_tasks.add_task(_run_reprocess, config_id)
    return {"detail": "Reprocess started", "config_id": config_id}


def _run_reprocess(config_id: int) -> None:
    """Re-filter and re-score all existing articles for a config using current filter settings."""
    db = SessionLocal()
    try:
        _status[config_id] = {
            "status": "running",
            "message": "Loading existing articles…",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "finished_at": None,
            "articles_added": 0,
            "error": None,
        }

        cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
        filter_row = (
            db.query(Filter).filter(Filter.id == cfg.filter_id).first()
            if cfg.filter_id else None
        )

        existing = db.query(Article).filter(Article.pipeline_config_id == config_id).all()
        if not existing:
            _status[config_id].update(status="done", message="No articles to reprocess",
                                      finished_at=datetime.now(timezone.utc).isoformat())
            return

        # Convert ORM objects to dicts for the service functions
        articles = [
            {"url": a.url, "title": a.title, "content": a.content,
             "published_at": a.published_at}
            for a in existing
        ]

        keyword_results: Dict[str, bool] = {}
        semantic_results: Dict[str, bool] = {}
        scored_articles = articles

        if filter_row:
            keywords = filter_row.keyword_filters or []
            semantic_filters = filter_row.semantic_filters or []
            llm_prompt = filter_row.llm_prompt or ""
            batch_size = filter_row.batch_size or 10

            if keywords and filter_row.keyword_enabled:
                _status[config_id]["message"] = "Re-applying keyword filter…"
                from services.filters import apply_keyword_filter
                passed_kw, failed_kw = apply_keyword_filter(articles, keywords)
                for a in passed_kw:
                    keyword_results[a["url"]] = True
                for a in failed_kw:
                    keyword_results[a["url"]] = False
                scored_articles = passed_kw

            if semantic_filters and filter_row.semantic_enabled and scored_articles:
                _status[config_id]["message"] = "Re-applying semantic filter…"
                from services.filters import apply_semantic_filter
                passed_sem, failed_sem = apply_semantic_filter(scored_articles, semantic_filters)
                for a in passed_sem:
                    semantic_results[a["url"]] = True
                for a in failed_sem:
                    semantic_results[a["url"]] = False
                scored_articles = passed_sem

            if llm_prompt and scored_articles:
                _status[config_id]["message"] = f"Re-scoring {len(scored_articles)} articles…"
                from services.scorer import score_articles
                scored_articles = score_articles(scored_articles, llm_prompt, batch_size, tags=filter_row.tags or [])

        # Build score lookup
        score_map = {a["url"]: a for a in scored_articles}

        # Update existing DB rows
        updated = 0
        for orm_article in existing:
            url = orm_article.url
            scored = score_map.get(url, {})
            orm_article.passed_keyword = keyword_results.get(url)
            orm_article.passed_semantic = semantic_results.get(url)
            if scored:
                orm_article.score = scored.get("score")
                orm_article.score_reasoning = scored.get("score_reasoning", "")
                orm_article.passed_llm = scored.get("passed_llm")
                orm_article.article_tags = scored.get("article_tags", [])
            else:
                # Didn't make it through filters — clear score
                orm_article.score = scored.get("score") if scored else orm_article.score
                orm_article.passed_llm = False if filter_row and filter_row.llm_prompt else None
            updated += 1

        db.commit()
        _status[config_id].update(
            status="done",
            message=f"Reprocessed {updated} articles",
            articles_added=0,
            finished_at=datetime.now(timezone.utc).isoformat(),
        )

    except Exception as e:
        logger.exception(f"Reprocess {config_id} failed: {e}")
        db.rollback()
        _status[config_id].update(status="error", message=str(e), error=str(e),
                                  finished_at=datetime.now(timezone.utc).isoformat())
    finally:
        db.close()


@router.get("/{config_id}/status")
def pipeline_status(config_id: int):
    status = _status.get(config_id)
    if not status:
        return {"status": "idle", "message": "Never run"}
    return status
