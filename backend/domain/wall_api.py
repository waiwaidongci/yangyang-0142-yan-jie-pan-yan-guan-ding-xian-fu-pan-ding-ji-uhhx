"""Wall registration, baseline policy, and hold layout revision endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field, StringConstraints

from domain import directory, revisioning, route_inventory
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["墙区与岩点版本"])
Code = Annotated[str, StringConstraints(min_length=2, max_length=30, pattern=r"^[A-Z0-9][A-Z0-9-]*$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Layout = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=240)]
PositiveID = Annotated[int, Path(ge=1)]
Staff = Depends(require("operator", "reviewer"))
Operator = Depends(require("operator"))
Reviewer = Depends(require("reviewer"))


class WallBody(BaseModel):
    code: Code
    name: Label
    minimum_testers: int = Field(default=3, ge=3, le=12)


class NewRoute(BaseModel):
    code: Code
    name: Label
    layout: Layout


class NewLayout(BaseModel):
    layout: Layout


class AnchorBody(BaseModel):
    version_id: int = Field(ge=1)
    grade: int = Field(ge=0, le=12)


@router.get("/walls")
def wall_list(actor=Staff):
    with transaction() as conn:
        return directory.zones(conn)


@router.post("/walls", status_code=201)
def create_wall(body: WallBody, actor=Operator):
    with transaction() as conn:
        return directory.add_zone(conn, body.code, body.name, body.minimum_testers)


@router.get("/walls/{zone_code}/route-versions")
def version_list(zone_code: Code, actor=Staff):
    with transaction() as conn:
        directory.zone(conn, zone_code)
        return route_inventory.versions(conn, zone_code)


@router.post("/walls/{zone_code}/routes", status_code=201)
def add_route(zone_code: Code, body: NewRoute, actor=Operator):
    with transaction() as conn:
        return revisioning.create(conn, zone_code, body.code, body.name, body.layout, actor["id"])


@router.get("/route-versions/{version_id}")
def read_version(version_id: PositiveID, actor=Staff):
    with transaction() as conn:
        return route_inventory.version(conn, version_id)


@router.post("/route-versions/{version_id}/revise", status_code=201)
def change_holds(version_id: PositiveID, body: NewLayout, actor=Operator):
    with transaction() as conn:
        return revisioning.revise(conn, version_id, body.layout, actor["id"])


@router.put("/walls/{zone_code}/anchor")
def add_anchor(zone_code: Code, body: AnchorBody, actor=Reviewer):
    with transaction() as conn:
        return revisioning.set_anchor(conn, zone_code, body.version_id, body.grade)
