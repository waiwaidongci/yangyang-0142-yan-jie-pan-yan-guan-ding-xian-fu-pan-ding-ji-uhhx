"""Model assessment and reviewer issuance endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from domain import grade_assessment, plaque_registry
from domain.wall_api import PositiveID, Reviewer, Staff
from foundation.db import transaction

router = APIRouter(tags=["定级评估与发牌"])


class PlaqueBody(BaseModel):
    assessment_id: UUID
    rationale: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


@router.post("/route-versions/{version_id}/grade-assessments", status_code=202)
def assess(version_id: PositiveID, actor=Staff):
    with transaction() as conn:
        return grade_assessment.request(conn, version_id)


@router.get("/grade-assessments/{assessment_id}")
def read_assessment(assessment_id: UUID, actor=Staff):
    with transaction() as conn:
        return grade_assessment.find(conn, assessment_id)


@router.post("/route-versions/{version_id}/plaque", status_code=201)
def issue(version_id: PositiveID, body: PlaqueBody, actor=Reviewer):
    with transaction() as conn:
        return plaque_registry.issue(conn, version_id, body.assessment_id, actor["id"], body.rationale)
