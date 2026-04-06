from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import Filter, FilterCreate, FilterOut, FilterUpdate

router = APIRouter(prefix="/filters", tags=["filters"])


@router.get("/", response_model=List[FilterOut])
def list_filters(db: Session = Depends(get_db)):
    return db.query(Filter).order_by(Filter.created_at.desc()).all()


@router.post("/", response_model=FilterOut, status_code=201)
def create_filter(body: FilterCreate, db: Session = Depends(get_db)):
    data = body.model_dump()
    # Convert SemanticFilterItem objects to plain dicts for JSON storage
    data["semantic_filters"] = [
        sf if isinstance(sf, dict) else sf.model_dump()
        for sf in data.get("semantic_filters", [])
    ]
    f = Filter(**data)
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


@router.get("/{filter_id}", response_model=FilterOut)
def get_filter(filter_id: int, db: Session = Depends(get_db)):
    f = db.query(Filter).filter(Filter.id == filter_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Filter not found")
    return f


@router.put("/{filter_id}", response_model=FilterOut)
def update_filter(filter_id: int, body: FilterUpdate, db: Session = Depends(get_db)):
    f = db.query(Filter).filter(Filter.id == filter_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Filter not found")
    data = body.model_dump(exclude_none=True)
    if "semantic_filters" in data:
        data["semantic_filters"] = [
            sf if isinstance(sf, dict) else sf.model_dump()
            for sf in data["semantic_filters"]
        ]
    for k, v in data.items():
        setattr(f, k, v)
    db.commit()
    db.refresh(f)
    return f


@router.delete("/{filter_id}", status_code=204)
def delete_filter(filter_id: int, db: Session = Depends(get_db)):
    f = db.query(Filter).filter(Filter.id == filter_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Filter not found")
    db.delete(f)
    db.commit()
