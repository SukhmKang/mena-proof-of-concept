from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, JSON, String, Text, UniqueConstraint,
)
from pydantic import BaseModel

from db import Base


# ---------------------------------------------------------------------------
# SQLAlchemy ORM models
# ---------------------------------------------------------------------------

class Feed(Base):
    __tablename__ = "feeds"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # rss | google_news | tavily | nitter
    config = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class Filter(Base):
    __tablename__ = "filters"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    keyword_filters = Column(JSON, default=list)   # List[str]
    semantic_filters = Column(JSON, default=list)  # List[{term, threshold}]
    keyword_enabled = Column(Boolean, default=True)
    semantic_enabled = Column(Boolean, default=True)
    llm_prompt = Column(Text, default="")
    batch_size = Column(Integer, default=10)
    tags = Column(JSON, default=list)              # List[str] — report section tags
    created_at = Column(DateTime, default=datetime.utcnow)


class PipelineConfig(Base):
    __tablename__ = "pipeline_configs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    feed_ids = Column(JSON, default=list)   # List[int]
    filter_id = Column(Integer, ForeignKey("filters.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("pipeline_config_id", "url", name="uq_config_url"),
    )

    id = Column(Integer, primary_key=True, index=True)
    pipeline_config_id = Column(Integer, ForeignKey("pipeline_configs.id"), nullable=False)
    title = Column(String, default="")
    url = Column(String, nullable=False)
    content = Column(Text, default="")
    published_at = Column(DateTime, nullable=True)
    fetched_at = Column(DateTime, default=datetime.utcnow)
    score = Column(Float, nullable=True)
    score_reasoning = Column(Text, default="")
    passed_keyword = Column(Boolean, nullable=True)
    passed_semantic = Column(Boolean, nullable=True)
    passed_llm = Column(Boolean, nullable=True)
    article_tags = Column(JSON, default=list)      # List[str] — assigned by LLM scorer


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_config_id = Column(Integer, ForeignKey("pipeline_configs.id"), nullable=False)
    days_back = Column(Integer, default=7)
    content = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

# Feed
class FeedCreate(BaseModel):
    name: str
    type: str
    config: dict = {}


class FeedUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    config: Optional[dict] = None


class FeedOut(BaseModel):
    id: int
    name: str
    type: str
    config: dict
    created_at: datetime

    model_config = {"from_attributes": True}


# Filter
class SemanticFilterItem(BaseModel):
    term: str
    threshold: float


class FilterCreate(BaseModel):
    name: str
    keyword_filters: List[str] = []
    semantic_filters: List[SemanticFilterItem] = []
    keyword_enabled: bool = True
    semantic_enabled: bool = True
    llm_prompt: str = ""
    batch_size: int = 10
    tags: List[str] = []


class FilterUpdate(BaseModel):
    name: Optional[str] = None
    keyword_filters: Optional[List[str]] = None
    semantic_filters: Optional[List[SemanticFilterItem]] = None
    keyword_enabled: Optional[bool] = None
    semantic_enabled: Optional[bool] = None
    llm_prompt: Optional[str] = None
    batch_size: Optional[int] = None
    tags: Optional[List[str]] = None


class FilterOut(BaseModel):
    id: int
    name: str
    keyword_filters: List[str]
    semantic_filters: List[dict]
    keyword_enabled: bool = True
    semantic_enabled: bool = True
    llm_prompt: str
    batch_size: int
    tags: List[str] = []
    created_at: datetime

    model_config = {"from_attributes": True}


# PipelineConfig
class PipelineConfigCreate(BaseModel):
    name: str
    feed_ids: List[int] = []
    filter_id: Optional[int] = None


class PipelineConfigUpdate(BaseModel):
    name: Optional[str] = None
    feed_ids: Optional[List[int]] = None
    filter_id: Optional[int] = None


class PipelineConfigOut(BaseModel):
    id: int
    name: str
    feed_ids: List[int]
    filter_id: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}


# Article
class ArticleOut(BaseModel):
    id: int
    pipeline_config_id: int
    title: str
    url: str
    content: str
    published_at: Optional[datetime]
    fetched_at: datetime
    score: Optional[float]
    score_reasoning: str
    passed_keyword: Optional[bool]
    passed_semantic: Optional[bool]
    passed_llm: Optional[bool]
    article_tags: List[str] = []

    model_config = {"from_attributes": True}


# Report
class ReportGenerateRequest(BaseModel):
    pipeline_config_id: int
    days_back: int = 7


class ReportOut(BaseModel):
    id: int
    pipeline_config_id: int
    days_back: int
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}
