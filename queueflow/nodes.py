from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Union, overload, TYPE_CHECKING

if TYPE_CHECKING:
    from .pipeline import Pipeline


@dataclass(frozen=True)
class Node:
    name: str

    def __rshift__(self, other: Union[Node, Pipeline]) -> Pipeline:
        from .pipeline import Pipeline

        if isinstance(other, Pipeline):
            return Pipeline((self,)) >> other
        return Pipeline((self, other))

    def __lshift__(self, other: Union[Node, Pipeline]) -> Pipeline:
        from .pipeline import Pipeline

        if isinstance(other, Pipeline):
            return other >> Pipeline((self,))
        return Pipeline((other, self))


@dataclass(frozen=True)
class Producer(Node):
    """
    Produce mensajes a partir de un iterable (finito o infinito).
    """
    source: Callable[[], Iterable[Any]]


@dataclass(frozen=True)
class Transform(Node):
    """
    Transforma cada mensaje.
    """
    fn: Callable[[Any], Any]


@dataclass(frozen=True)
class Consumer(Node):
    """
    Consume (side-effects).
    """
    fn: Callable[[Any], None]
