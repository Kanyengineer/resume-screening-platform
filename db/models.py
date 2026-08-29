"""
models.py
---------
SQLAlchemy ORM models for the resume screening app (Postgres).

Matches the flow already in batch_screener.py / matcher.py:
one JD -> one screening_round -> many candidates (created fresh
each time a batch is run). Candidates are NOT reused across rounds;
if the same resume is screened against a different JD, it becomes
a new candidate row tied to the new round.
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    Float,
    String,
    Text,
    ForeignKey,
    DateTime,
    JSON,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Recruiter(Base):
    __tablename__ = "recruiters"

    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    job_descriptions = relationship("JobDescription", back_populates="recruiter")
    screening_rounds = relationship("ScreeningRound", back_populates="recruiter")


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id = Column(Integer, primary_key=True)
    recruiter_id = Column(Integer, ForeignKey("recruiters.id"), nullable=False)
    title = Column(String, nullable=False)
    raw_text = Column(Text, nullable=False)
    parsed_skills = Column(JSON, default=list)  # required_skills list from jd_parser
    experience_years_required = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    recruiter = relationship("Recruiter", back_populates="job_descriptions")
    screening_rounds = relationship("ScreeningRound", back_populates="job_description")


class ScreeningRound(Base):
    __tablename__ = "screening_rounds"

    id = Column(Integer, primary_key=True)
    recruiter_id = Column(Integer, ForeignKey("recruiters.id"), nullable=False)
    job_description_id = Column(Integer, ForeignKey("job_descriptions.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    recruiter = relationship("Recruiter", back_populates="screening_rounds")
    job_description = relationship("JobDescription", back_populates="screening_rounds")
    candidates = relationship("Candidate", back_populates="screening_round", cascade="all, delete-orphan")
    fairness_flags = relationship("FairnessFlag", back_populates="screening_round", cascade="all, delete-orphan")


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True)
    screening_round_id = Column(Integer, ForeignKey("screening_rounds.id"), nullable=False)

    filename = Column(String, nullable=False)
    name = Column(String, default="Unknown")

    overall_score = Column(Float, default=0)
    skill_overlap_score = Column(Float, default=0)
    semantic_similarity_score = Column(Float, default=0)

    matched_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    extra_skills = Column(JSON, default=list)

    experience_match = Column(String, default="N/A")
    suggestions = Column(JSON, default=list)

    warning = Column(String, nullable=True)
    error = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    screening_round = relationship("ScreeningRound", back_populates="candidates")
    interview_session = relationship(
        "InterviewSession", back_populates="candidate", uselist=False, cascade="all, delete-orphan"
    )


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, unique=True)

    questions = Column(JSON, default=list)
    answers = Column(JSON, default=list)
    evaluation_report = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="interview_session")


class FairnessFlag(Base):
    __tablename__ = "fairness_flags"

    id = Column(Integer, primary_key=True)
    screening_round_id = Column(Integer, ForeignKey("screening_rounds.id"), nullable=False)

    flag_type = Column(String, nullable=False)  # e.g. "keyword_overreliance"
    description = Column(Text, nullable=False)
    affected_candidate_ids = Column(JSON, default=list)

    created_at = Column(DateTime, default=datetime.utcnow)

    screening_round = relationship("ScreeningRound", back_populates="fairness_flags")
