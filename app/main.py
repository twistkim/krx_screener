from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.settings import settings
from app.routers.pages import router as pages_router
from app.routers.api_krx import router as api_krx_router
from app.routers.api_admin import router as api_admin_router
from app.routers.api_screen import router as api_screen_router
from app.routers.api_chart import router as api_chart_router

app = FastAPI(title=settings.APP_NAME)

app.mount("/static", StaticFiles(directory=str(settings.STATIC_DIR)), name="static")

app.include_router(pages_router)
app.include_router(api_krx_router, prefix="/api")
app.include_router(api_admin_router, prefix="/api")
app.include_router(api_screen_router, prefix="/api")
app.include_router(api_chart_router, prefix="/api")

