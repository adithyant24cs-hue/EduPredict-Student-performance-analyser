
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes.health import router as health_router
from backend.api.routes.students import router as students_router
from backend.api.routes.predictions import router as predictions_router
from backend.api.routes.dashboard import router as dashboard_router
from backend.api.routes.analytics import router as analytics_router

app = FastAPI(
    title="EduPredict API",
    description="Local academic analytics and student risk prediction API",
    version="1.0.0"
)

# Allow the local React frontend to communicate with FastAPI.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# Register API routes
app.include_router(health_router, prefix="/api")
app.include_router(students_router, prefix="/api")
app.include_router(predictions_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")


@app.get("/")
def root():
    return {"application": "EduPredict", "status": "running"}
