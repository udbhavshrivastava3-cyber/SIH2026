from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.business import router as business_router
from app.api.v1.financials import router as financials_router
from app.api.v1.analysis import router as analysis_router
from app.api.v1.chat import router as chat_router
from app.api.v1.reports import router as reports_router
from app.api.v1.admin import router as admin_router
from app.api.v1.geo import router as geo_router
from app.api.v1.raw_materials import router as raw_materials_router
from app.api.v1.locations import router as locations_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(business_router)
api_router.include_router(financials_router)
api_router.include_router(analysis_router)
api_router.include_router(chat_router)
api_router.include_router(reports_router)
api_router.include_router(admin_router)
api_router.include_router(geo_router)
api_router.include_router(raw_materials_router)
api_router.include_router(locations_router)
