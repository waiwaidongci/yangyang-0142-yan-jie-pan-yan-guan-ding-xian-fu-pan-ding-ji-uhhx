"""Read-only lookup of the grades currently displayed by the gym."""

from fastapi import APIRouter, Depends

from domain import directory, plaque_registry
from domain.wall_api import Code
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["前台等级牌"])


@router.get("/grade-board")
def board(zone: Code | None = None, actor=Depends(require())):
    with transaction() as conn:
        if zone is not None:
            directory.zone(conn, zone)
        return plaque_registry.active_board(conn, zone)
