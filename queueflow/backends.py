from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, Protocol, runtime_checkable
import queue
import threading

EOS = object()
logger = logging.getLogger("queueflow")

@runtime_checkable
class QueueBackend(Protocol):
    """
    Contrato mínimo para backends de colas / pubsub.
    """
    def create_channel(self, name: str) -> str:
        ...

    def publish(self, channel: str, message: Any) -> None:
        ...

    def subscribe(self, channel: str, *, stop: threading.Event) -> Subscription:
        ...

    def close(self) -> None:
        ...


@dataclass
class Subscription:
    """
    Iterador bloqueante con timeout que respeta un stop_event.
    """
    _q: queue.Queue[Any]
    _stop: threading.Event

    def __iter__(self):
        while not self._stop.is_set():
            try:
                yield self._q.get(timeout=0.1)
            except queue.Empty:
                continue


@dataclass
class InMemoryBackend(QueueBackend):
    """
    Backend de referencia (MVP): pubsub en memoria.
    - Cada subscribe crea su propia cola interna.
    - publish replica el mensaje a todas las suscripciones del canal.
    """
    _channels: Dict[str, list[queue.Queue[Any]]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _closed: bool = False

    def create_channel(self, name: str) -> str:
        with self._lock:
            self._channels.setdefault(name, [])
        return name

    def publish(self, channel: str, message: Any) -> None:
        with self._lock:
            if self._closed:
                return
            subscribers = list(self._channels.get(channel, []))
        for q in subscribers:
            q.put(message)

    def subscribe(self, channel: str, *, stop: threading.Event) -> Subscription:
        q: queue.Queue[Any] = queue.Queue()
        with self._lock:
            if self._closed:
                raise RuntimeError("Backend cerrado; no se puede suscribir.")
            self._channels.setdefault(channel, []).append(q)
        return Subscription(_q=q, _stop=stop)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._channels.clear()


@dataclass
class WorkQueueBackend:
    """
    Backend de cola de trabajo:
    - Un canal = una única cola compartida.
    - Si hay múltiples subscribers, compiten por los mensajes (cada msg lo recibe uno).
    """
    _queues: Dict[str, "queue.Queue[Any]"] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _closed: bool = False

    def create_channel(self, name: str) -> str:
        with self._lock:
            self._queues.setdefault(name, queue.Queue())
        return name

    def publish(self, channel: str, message: Any) -> None:
        with self._lock:
            if self._closed:
                return
            q = self._queues.setdefault(channel, queue.Queue())
        q.put(message)

    def subscribe(self, channel: str, *, stop: threading.Event) -> Subscription:
        with self._lock:
            if self._closed:
                raise RuntimeError("Backend cerrado; no se puede suscribir.")
            q = self._queues.setdefault(channel, queue.Queue())
        return Subscription(_q=q, _stop=stop)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._queues.clear()


@dataclass
class TracingBackend(QueueBackend):
    """
    Decorador: envuelve cualquier backend y traza publish/subscribe.
    Útil para debugging del pipeline sin cambiar nada de la DSL.
    """
    inner: Any
    log: logging.Logger = logger

    def create_channel(self, name: str) -> str:
        ch = self.inner.create_channel(name)
        self.log.info("create_channel name=%s -> %s", name, ch)
        return ch

    def publish(self, channel: str, message: Any) -> None:
        self.log.info("publish channel=%s message=%r", channel, message)
        self.inner.publish(channel, message)

    def subscribe(self, channel: str, *, stop: threading.Event):
        self.log.info("subscribe channel=%s", channel)
        base_sub = self.inner.subscribe(channel, stop=stop)

        class _TracingSub:
            def __iter__(self_nonlocal):
                for msg in base_sub:
                    self.log.info("recv channel=%s message=%r", channel, msg)
                    yield msg

        return _TracingSub()

    def close(self) -> None:
        self.log.info("close()")
        self.inner.close()
