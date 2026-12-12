from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings

DataSourceMode = Literal["live", "demo"]


@dataclass(frozen=True)
class IntegrationResult:
    """Standard wrapper ensuring external vs. demo responses are always explicitly labeled."""

    data: dict | list
    data_source: DataSourceMode
    notice: str | None = None


def should_use_live_mode(has_credentials: bool) -> bool:
    """Resolve whether an external client should execute a live request or return Demo Mode."""
    mode = get_settings().EXTERNAL_MODE
    if mode == "demo":
        return False
    if mode == "live":
        return has_credentials
    return has_credentials
