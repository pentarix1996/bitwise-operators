from __future__ import annotations

from contextvars import ContextVar, Token
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Optional

from .backends import QueueBackend

_current_backend: ContextVar[Optional[QueueBackend]] = ContextVar(
    "queueflow_current_backend", default=None
)


def current_backend() -> Optional[QueueBackend]:
    return _current_backend.get()


@dataclass
class BackendScope(AbstractContextManager["BackendScope"]):
    """
    Contexto para seleccionar backend de colas "por defecto" para la DSL.
    """
    backend: QueueBackend
    _token: Token | None = None

    def __enter__(self) -> BackendScope:
        self._token = _current_backend.set(self.backend)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._token is not None:
            _current_backend.reset(self._token)
            self._token = None
