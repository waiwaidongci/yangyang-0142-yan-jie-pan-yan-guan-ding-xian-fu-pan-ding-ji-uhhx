"""Pseudonymous tester registry and repeat-climb evidence endpoints."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from domain import blind_rounds, comparison_intake, directory
from domain.wall_api import Code, Operator, PositiveID, Staff
from foundation.db import transaction

router = APIRouter(tags=["盲测复攀"])


class TesterBody(BaseModel):
    code: Code


class RoundBody(BaseModel):
    session_code: Code


class PairingBody(BaseModel):
    reference_version: int = Field(ge=1)
    tester_code: Code
    verdict: Literal["harder", "easier"]


@router.get("/blind-testers")
def known_testers(actor=Staff):
    with transaction() as conn:
        return directory.testers(conn)


@router.post("/blind-testers", status_code=201)
def add_tester(body: TesterBody, actor=Operator):
    with transaction() as conn:
        return directory.register_tester(conn, body.code)


@router.get("/route-versions/{version_id}/repeat-rounds")
def rounds(version_id: PositiveID, actor=Staff):
    with transaction() as conn:
        return blind_rounds.list_rounds(conn, version_id)


@router.post("/route-versions/{version_id}/repeat-rounds", status_code=201)
def begin(version_id: PositiveID, body: RoundBody, actor=Operator):
    with transaction() as conn:
        return blind_rounds.open_round(conn, version_id, body.session_code, actor["id"])


@router.post("/repeat-rounds/{round_id}/comparisons", status_code=201)
def add_comparison(round_id: PositiveID, body: PairingBody, actor=Operator):
    with transaction() as conn:
        return comparison_intake.record(conn, round_id, body.reference_version, body.tester_code, body.verdict)


@router.post("/repeat-rounds/{round_id}/close")
def seal(round_id: PositiveID, actor=Operator):
    with transaction() as conn:
        return blind_rounds.close_round(conn, round_id)


@router.post("/repeat-rounds/{round_id}/void")
def invalidate(round_id: PositiveID, actor=Operator):
    """Mark a late-arriving session as void and withdraw dependent plaques."""
    with transaction() as conn:
        return blind_rounds.void_round(conn, round_id)
