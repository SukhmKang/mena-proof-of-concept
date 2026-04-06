from datetime import datetime, timezone, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import Article, PipelineConfig, Report, ReportGenerateRequest, ReportOut

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportOut, status_code=201)
def generate_report(body: ReportGenerateRequest, db: Session = Depends(get_db)):
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == body.pipeline_config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")

    cutoff = datetime.utcnow() - timedelta(days=body.days_back)
    articles = (
        db.query(Article)
        .filter(
            Article.pipeline_config_id == body.pipeline_config_id,
            Article.fetched_at >= cutoff,
        )
        .order_by(Article.score.desc().nullslast())
        .all()
    )

    article_dicts = [
        {
            "title": a.title,
            "url": a.url,
            "content": a.content,
            "score": a.score,
            "score_reasoning": a.score_reasoning,
            "published_at": a.published_at,
            "article_tags": a.article_tags or [],
        }
        for a in articles
    ]

    from services.reporter import generate_report as _generate
    content = _generate(article_dicts, body.days_back)

    report = Report(
        pipeline_config_id=body.pipeline_config_id,
        days_back=body.days_back,
        content=content,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/", response_model=List[ReportOut])
def list_reports(db: Session = Depends(get_db)):
    return db.query(Report).order_by(Report.created_at.desc()).all()


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    return r


@router.delete("/{report_id}", status_code=204)
def delete_report(report_id: int, db: Session = Depends(get_db)):
    r = db.query(Report).filter(Report.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    db.delete(r)
    db.commit()
