import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./news_intelligence.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate():
    """Add columns that may be missing from databases created before schema changes."""
    migrations = [
        ("filters", "keyword_enabled", "BOOLEAN DEFAULT 1"),
        ("filters", "semantic_enabled", "BOOLEAN DEFAULT 1"),
        ("filters", "tags", "JSON DEFAULT '[]'"),
        ("articles", "article_tags", "JSON DEFAULT '[]'"),
    ]
    with engine.connect() as conn:
        for table, col, col_def in migrations:
            from sqlalchemy import text
            result = conn.execute(text(f"PRAGMA table_info({table})"))
            existing = [row[1] for row in result.fetchall()]
            if col not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}"))
                conn.commit()


def init_db():
    # Import all models so Base.metadata knows about them
    from models import Feed, Filter, PipelineConfig, Article, Report  # noqa
    Base.metadata.create_all(bind=engine)
    _migrate()
