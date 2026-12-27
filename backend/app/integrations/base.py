import re
from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings

DataSourceMode = Literal["live", "demo"]
ResolvedMode = Literal["live", "demo", "unconfigured"]

_EXACT_PLACEHOLDER_VALUES = frozenset(
    {
        "none",
        "null",
        "undefined",
        "changeme",
        "change_me",
        "change-me",
        "placeholder",
        "secret",
        "test",
        "dummy",
        "sample",
        "demo",
        "api_key",
        "apikey",
        "your_api_key",
    }
)
_PLACEHOLDER_PREFIXES = (
    "your_",
    "your-",
    "change_me",
    "change-me",
    "replace_with",
    "replace-with",
    "replace_me",
    "replace-me",
    "placeholder_",
    "placeholder-",
    "example_",
    "example-",
)
_PLACEHOLDER_DELIMITED_TOKENS = frozenset(
    {
        "placeholder",
        "changeme",
        "replace_me",
        "replace_with",
        "your",
        "example",
        "dummy",
        "sample",
    }
)
_BRACKETED_PLACEHOLDER_RE = re.compile(r"^(?:<[^>]+>|\[[^\]]+\]|\{[^}]+\})$")


@dataclass(frozen=True)
class IntegrationResult:
    """Standard wrapper ensuring external vs. demo responses are always explicitly labeled."""

    data: dict | list
    data_source: DataSourceMode
    notice: str | None = None


def is_configured_credential(raw_value: str | None) -> bool:
    """Return True only when an external API credential is non-empty and non-placeholder."""
    if not raw_value:
        return False
    cleaned = raw_value.strip()
    if len(cleaned) < 8:
        return False
    if _BRACKETED_PLACEHOLDER_RE.match(cleaned):
        return False
    lowered = cleaned.lower()
    if lowered in _EXACT_PLACEHOLDER_VALUES:
        return False
    if lowered.startswith(_PLACEHOLDER_PREFIXES):
        return False
    delimited_tokens = {tok for tok in re.split(r"[-_.\s:/]+", lowered) if tok}
    if delimited_tokens & _PLACEHOLDER_DELIMITED_TOKENS:
        return False
    return True


def resolve_integration_mode(
    has_credentials: bool,
    external_mode: str | None = None,
) -> ResolvedMode:
    """Resolve explicit live, demo, or unconfigured state from EXTERNAL_MODE."""
    mode = external_mode or get_settings().EXTERNAL_MODE
    if mode == "demo":
        return "demo"
    if mode == "live":
        return "live" if has_credentials else "unconfigured"
    return "live" if has_credentials else "demo"


def should_use_live_mode(has_credentials: bool) -> bool:
    """Resolve whether an external client should execute a live request or return Demo Mode."""
    return resolve_integration_mode(has_credentials) == "live"
