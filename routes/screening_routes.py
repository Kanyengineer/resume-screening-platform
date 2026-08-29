"""
screening_routes.py
--------------------
FastAPI endpoint that wraps the existing screen_multiple_resumes() pipeline
and persists the results as a ScreeningRound + Candidate rows.

Flow per request:
    1. Save uploaded resume files to a temp dir
    2. Run the existing batch screening logic (unchanged)
    3. Create one ScreeningRound row
    4. Bulk-insert the results as Candidate rows tied to that round
    5. Return the round id + ranked candidates

Auth: assumes a get_current_recruiter dependency exists (JWT) that
returns the logged-in Recruiter. Swap in your actual auth dependency
once it's built - stubbed here so this file is usable standalone.
"""

import os
import shutil
import tempfile

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Recruiter, JobDescription, ScreeningRound, Candidate

try:
    from matcher.batch_screener import screen_multiple_resumes
    from parser.jd_parser import extract_jd_info
except ImportError:
    from batch_screener import screen_multiple_resumes
    from jd_parser import extract_jd_info

router = APIRouter(prefix="/screening", tags=["screening"])


# --- stub until JWT auth is wired in ---
def get_current_recruiter(db: Session = Depends(get_db)) -> Recruiter:
    recruiter = db.query(Recruiter).first()
    if not recruiter:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return recruiter


@router.post("/batch")
async def run_batch_screening(
    jd_text: str = Form(...),
    jd_title: str = Form(...),
    resumes: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    """
    Accepts a JD (text) and multiple resume PDFs, runs the existing
    matching pipeline, persists the round + candidates, and returns
    the ranked results.
    """
    jd_info = extract_jd_info(jd_text)

    job_description = JobDescription(
        recruiter_id=recruiter.id,
        title=jd_title,
        raw_text=jd_text,
        parsed_skills=jd_info.get("required_skills", []),
        experience_years_required=jd_info.get("experience_years_required", 0),
    )
    db.add(job_description)
    db.flush()  # get job_description.id without committing yet

    tmp_dir = tempfile.mkdtemp()
    resume_paths = []
    try:
        for upload in resumes:
            dest_path = os.path.join(tmp_dir, upload.filename)
            with open(dest_path, "wb") as f:
                shutil.copyfileobj(upload.file, f)
            resume_paths.append(dest_path)

        results = screen_multiple_resumes(resume_paths, jd_info, jd_text)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    screening_round = ScreeningRound(
        recruiter_id=recruiter.id,
        job_description_id=job_description.id,
    )
    db.add(screening_round)
    db.flush()

    candidate_rows = []
    for r in results:
        candidate_rows.append(
            Candidate(
                screening_round_id=screening_round.id,
                filename=r["filename"],
                name=r["name"],
                overall_score=r["overall_score"],
                skill_overlap_score=r["skill_overlap_score"],
                semantic_similarity_score=r["semantic_similarity_score"],
                matched_skills=r["matched_skills"],
                missing_skills=r["missing_skills"],
                extra_skills=r.get("extra_skills", []),
                experience_match=r["experience_match"],
                suggestions=r["suggestions"],
                warning=r.get("warning"),
                error=r.get("error"),
            )
        )
    db.add_all(candidate_rows)
    db.commit()

    return {
        "screening_round_id": screening_round.id,
        "job_description_id": job_description.id,
        "candidates": results,
    }
