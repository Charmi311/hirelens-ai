from collections.abc import Callable
from threading import Lock
from typing import Any


class LazyModelRegistry:
    """Thread-safe lazy loader and in-memory cache for ML/NLP models."""

    def __init__(self) -> None:
        self._cache: dict[str, Any] = {}
        self._lock = Lock()

    def get_or_load(self, key: str, loader: Callable[[], Any]) -> Any:
        if key in self._cache:
            return self._cache[key]
        with self._lock:
            if key not in self._cache:
                self._cache[key] = loader()
            return self._cache[key]

    def is_loaded(self, key: str) -> bool:
        return key in self._cache

    def loaded_keys(self) -> list[str]:
        return list(self._cache.keys())

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()


model_registry = LazyModelRegistry()
