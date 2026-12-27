from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.integrations.base import is_configured_credential, resolve_integration_mode
from app.schemas.health import HealthResponse

router = APIRouter(tags=["System"])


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
        "gemini": resolve_integration_mode(
            is_configured_credential(settings.GEMINI_API_KEY),
            external_mode=settings.EXTERNAL_MODE,
        ),
        "adzuna": resolve_integration_mode(
            is_configured_credential(settings.ADZUNA_APP_ID)
            and is_configured_credential(settings.ADZUNA_APP_KEY),
            external_mode=settings.EXTERNAL_MODE,
        ),
        "judge0": resolve_integration_mode(
            is_configured_credential(settings.JUDGE0_API_KEY),
            external_mode=settings.EXTERNAL_MODE,
        ),
        "youtube": resolve_integration_mode(
            is_configured_credential(settings.YOUTUBE_API_KEY),
            external_mode=settings.EXTERNAL_MODE,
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
