"""
database.py
-----------
SQLAlchemy engine, session, and FastAPI dependency for DB access.

Reads the connection string from the DATABASE_URL env var, e.g.:
    postgresql://user:password@localhost:5432/resume_screener

Add DATABASE_URL to your .env file (already present in the project).
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/resume_screener")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Creates all tables. Call once on startup (or use Alembic migrations later)."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yields a DB session, closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
