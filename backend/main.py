import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import Base, engine
import models  # noqa: F401 - ensures SQLAlchemy registers all ORM tables before create_all
from routes.analysis_routes import router as analysis_router
from routes.dataset_routes import router as dataset_router
from routes.history_routes import router as history_router
from services.file_service import ensure_upload_dir, get_max_upload_mb


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite tables and upload folder on application startup."""
    ensure_upload_dir()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AI Data Analyst Agent API",
    description="Backend API for uploading CSV/Excel datasets and analyzing them with Gemini + Pandas.",
    version="1.0.0",
    lifespan=lifespan,
)

raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dataset_router)
app.include_router(analysis_router)
app.include_router(history_router)


@app.get("/api/health")
def health_check():
    """Verify backend health and check whether Gemini API configuration is present."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_configured = bool(api_key and api_key != "your_gemini_api_key_here")
    return {
        "status": "ok",
        "gemini_configured": gemini_configured,
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        "max_upload_mb": get_max_upload_mb(),
    }
