"""Read-only lookup of the grades currently displayed by the gym."""

from fastapi import APIRouter, Depends, HTTPException

from domain import directory, plaque_registry
from domain.wall_api import Code
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["前台等级牌"])

# The beginner/experience class only climbs V3 and below.
EXPERIENCE_MAX_GRADE = 3


@router.get("/grade-board")
def board(zone: Code | None = None, max_grade: int | None = None, experience: bool = False,
          actor=Depends(require())):
    """Current plaques.  ``experience=true`` limits the board to V3 and below
    so the beginner class can pick practice lines from it."""
    if max_grade is not None and not 0 <= max_grade <= 12:
        raise HTTPException(422, "最高档位必须在 V0–V12 之间")
    if experience:
        max_grade = EXPERIENCE_MAX_GRADE if max_grade is None else min(max_grade, EXPERIENCE_MAX_GRADE)
    with transaction() as conn:
        if zone is not None:
            directory.zone(conn, zone)
        return plaque_registry.active_board(conn, zone, max_grade)
