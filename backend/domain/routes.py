"""Mount the feature endpoints independently of the infrastructure routers."""

from fastapi import APIRouter

from domain import blind_api, front_desk, grade_api, wall_api

router = APIRouter()
for feature in (wall_api, blind_api, grade_api, front_desk):
    router.include_router(feature.router)
