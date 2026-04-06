from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import Feed, FeedCreate, FeedOut, FeedUpdate

router = APIRouter(prefix="/feeds", tags=["feeds"])


@router.get("/", response_model=List[FeedOut])
def list_feeds(db: Session = Depends(get_db)):
    return db.query(Feed).order_by(Feed.created_at.desc()).all()


@router.post("/", response_model=FeedOut, status_code=201)
def create_feed(body: FeedCreate, db: Session = Depends(get_db)):
    feed = Feed(**body.model_dump())
    db.add(feed)
    db.commit()
    db.refresh(feed)
    return feed


@router.get("/{feed_id}", response_model=FeedOut)
def get_feed(feed_id: int, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")
    return feed


@router.put("/{feed_id}", response_model=FeedOut)
def update_feed(feed_id: int, body: FeedUpdate, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(feed, k, v)
    db.commit()
    db.refresh(feed)
    return feed


@router.delete("/{feed_id}", status_code=204)
def delete_feed(feed_id: int, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")
    db.delete(feed)
    db.commit()
