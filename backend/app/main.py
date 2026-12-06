import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.doctors import router as doctors_router
from app.api.medicine_templates import router as medicine_templates_router
from app.api.patients import router as patients_router
from app.api.prescriptions import router as prescriptions_router
from app.api.visits import router as visits_router
from app.core.config import settings
from app.core.database import Base, engine
from app.core.logging import configure_logging

configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    logger.info("Application started (env=%s)", settings.app_env)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.include_router(doctors_router)
app.include_router(patients_router)
app.include_router(visits_router)
app.include_router(prescriptions_router)
app.include_router(medicine_templates_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
