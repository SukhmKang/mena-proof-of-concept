from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import PipelineConfig, PipelineConfigCreate, PipelineConfigOut, PipelineConfigUpdate

router = APIRouter(prefix="/configs", tags=["pipeline_configs"])


@router.get("/", response_model=List[PipelineConfigOut])
def list_configs(db: Session = Depends(get_db)):
    return db.query(PipelineConfig).order_by(PipelineConfig.created_at.desc()).all()


@router.post("/", response_model=PipelineConfigOut, status_code=201)
def create_config(body: PipelineConfigCreate, db: Session = Depends(get_db)):
    cfg = PipelineConfig(**body.model_dump())
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


@router.get("/{config_id}", response_model=PipelineConfigOut)
def get_config(config_id: int, db: Session = Depends(get_db)):
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")
    return cfg


@router.put("/{config_id}", response_model=PipelineConfigOut)
def update_config(config_id: int, body: PipelineConfigUpdate, db: Session = Depends(get_db)):
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(cfg, k, v)
    db.commit()
    db.refresh(cfg)
    return cfg


@router.delete("/{config_id}", status_code=204)
def delete_config(config_id: int, db: Session = Depends(get_db)):
    cfg = db.query(PipelineConfig).filter(PipelineConfig.id == config_id).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Pipeline config not found")
    db.delete(cfg)
    db.commit()
