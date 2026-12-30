from uuid import UUID

from fastapi import APIRouter, Request, Query
from services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _svc(request: Request) -> AnalyticsService:
    return AnalyticsService(generator=request.app.state.registry.generator)


# ── Parent endpoints ──────────────────────────────────────────────────────────

@router.get("/student/{student_id}/weekly-summary")
async def weekly_summary(student_id: str, request: Request):
    """Parent: weekly progress summary with AI-generated plain-language report."""
    return await _svc(request).weekly_summary(student_id)


@router.get("/engagement/{student_id}")
async def engagement(student_id: str, request: Request):
    """Engagement metrics: total sessions, assessments, study time."""
    return await _svc(request).engagement(student_id)


@router.get("/learning-curve/{student_id}/{topic_id}")
async def learning_curve(student_id: str, topic_id: str, request: Request):
    """Historical mastery progress for a student on a specific topic."""
    return await _svc(request).learning_curve(student_id, topic_id)


# ── Teacher endpoints ─────────────────────────────────────────────────────────

@router.get("/subject/{subject_id}/at-risk")
async def at_risk_students(
    subject_id: str,
    request: Request,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    student_id: list[UUID] | None = Query(default=None),
):
    """Teacher: students at risk of falling behind in a subject."""
    student_ids = [str(s) for s in student_id] if student_id else None
    return await _svc(request).at_risk_students(subject_id, limit=limit, offset=offset, student_ids=student_ids)


@router.get("/subject/{subject_id}/class-performance")
async def class_performance(
    subject_id: str,
    request: Request,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    student_id: list[UUID] | None = Query(default=None),
):
    """Teacher: per-topic class performance — which topics need re-teaching."""
    student_ids = [str(s) for s in student_id] if student_id else None
    return await _svc(request).class_performance(subject_id, limit=limit, offset=offset, student_ids=student_ids)