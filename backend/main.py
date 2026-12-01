from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes.academic_prediction import router as academic_prediction_router
from backend.api.routes.analytics import router as analytics_router
from backend.api.routes.batches import router as batches_router
from backend.api.routes.dashboard import router as dashboard_router
from backend.api.routes.datasets import router as datasets_router
from backend.api.routes.health import router as health_router
from backend.api.routes.insights import router as insights_router
from backend.api.routes.models import router as models_router
from backend.api.routes.notifications import router as notifications_router
from backend.api.routes.pdf import router as pdf_router
from backend.api.routes.predictions import router as predictions_router
from backend.api.routes.reports import router as reports_router
from backend.api.routes.settings import router as settings_router
from backend.api.routes.students import router as students_router
from backend.api.routes.system import router as system_router
from backend.core.config import APP_NAME, APP_VERSION, RESOURCE_ROOT, get_cors_origins
from backend.core.logging_config import configure_logging, shutdown_logging
from backend.database.migrations import run_migrations

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log = configure_logging()
    run_migrations()
    log.info("EduPredict API started (version %s).", APP_VERSION)
    yield
    log.info("EduPredict API shutting down.")
    shutdown_logging()


app = FastAPI(
    title=f"{APP_NAME} API",
    description="Local academic analytics and student risk prediction API",
    version=APP_VERSION,
    lifespan=lifespan,
)

# Allow the local React / desktop shell to communicate with FastAPI.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    errors = [
        {
            "field": ".".join(str(loc) for loc in err.get("loc", [])),
            "message": err.get("msg", "Invalid value"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation failed. Please check the submitted fields.",
            "errors": errors,
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled error on %s %s: %s",
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred."},
    )


# Register API routes
app.include_router(health_router, prefix="/api")
app.include_router(students_router, prefix="/api")
app.include_router(predictions_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
app.include_router(pdf_router, prefix="/api")
app.include_router(datasets_router, prefix="/api")
app.include_router(academic_prediction_router, prefix="/api")
app.include_router(insights_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(models_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(system_router, prefix="/api")
app.include_router(batches_router, prefix="/api")

FRONTEND_DIST = RESOURCE_ROOT / "desktop" / "dist"
if (FRONTEND_DIST / "assets").exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST / "assets")),
        name="frontend-assets",
    )


@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "running",
    }
