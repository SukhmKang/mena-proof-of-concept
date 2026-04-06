from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db import get_db
from models import Article, ArticleOut

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("/", response_model=List[ArticleOut])
def list_articles(
    config_id: Optional[int] = Query(None),
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    max_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    passed_only: bool = Query(False),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Article)

    if config_id is not None:
        q = q.filter(Article.pipeline_config_id == config_id)
    if min_score is not None:
        q = q.filter(Article.score >= min_score)
    if max_score is not None:
        q = q.filter(Article.score <= max_score)
    if date_from is not None:
        q = q.filter(Article.fetched_at >= date_from)
    if date_to is not None:
        q = q.filter(Article.fetched_at <= date_to)
    if passed_only:
        # Article passes if all configured filters (non-null) are True
        q = q.filter(
            (Article.passed_keyword.is_(None) | Article.passed_keyword.is_(True)),
            (Article.passed_semantic.is_(None) | Article.passed_semantic.is_(True)),
            (Article.passed_llm.is_(None) | Article.passed_llm.is_(True)),
        )

    return (
        q.order_by(Article.fetched_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/stats")
def article_stats(
    config_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """Summary stats for the dashboard."""
    from sqlalchemy import func
    from datetime import timezone, timedelta

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    q = db.query(Article)
    if config_id is not None:
        q = q.filter(Article.pipeline_config_id == config_id)

    total = q.count()
    today_count = q.filter(Article.fetched_at >= today_start).count()

    scores = [a.score for a in q.filter(Article.score.isnot(None)).all()]
    avg_score = round(sum(scores) / len(scores), 3) if scores else None

    # Last 7 days daily breakdown
    daily = []
    for i in range(6, -1, -1):
        day_start = today_start - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        day_q = q.filter(Article.fetched_at >= day_start, Article.fetched_at < day_end)
        day_articles = day_q.all()
        day_scores = [a.score for a in day_articles if a.score is not None]
        daily.append({
            "date": day_start.date().isoformat(),
            "count": len(day_articles),
            "avg_score": round(sum(day_scores) / len(day_scores), 3) if day_scores else None,
        })

    return {
        "total": total,
        "today": today_count,
        "avg_score": avg_score,
        "daily": daily,
    }
