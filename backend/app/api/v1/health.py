from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.health import HealthResponse

router = APIRouter(tags=["System"])


def _resolve_integration_mode(has_credentials: bool, global_mode: str) -> str:
    if global_mode == "demo":
        return "demo"
    if global_mode == "live":
        return "live" if has_credentials else "unconfigured"
    return "live" if has_credentials else "demo"


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    """Verify API status, database connectivity, and Live vs. Demo integration mode."""
    settings = get_settings()
    db_status = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    integrations = {
        "gemini": _resolve_integration_mode(bool(settings.GEMINI_API_KEY), settings.EXTERNAL_MODE),
        "adzuna": _resolve_integration_mode(
            bool(settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY),
            settings.EXTERNAL_MODE,
        ),
        "judge0": _resolve_integration_mode(
            bool(settings.JUDGE0_API_KEY), settings.EXTERNAL_MODE
        ),
        "youtube": _resolve_integration_mode(
            bool(settings.YOUTUBE_API_KEY), settings.EXTERNAL_MODE
        ),
    }

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        database=db_status,
        external_mode=settings.EXTERNAL_MODE,
        integrations=integrations,
    )
