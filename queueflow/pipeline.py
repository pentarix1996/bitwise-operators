from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from typing import Optional, Sequence, Tuple, Union

from .backends import EOS, QueueBackend
from .context import current_backend
from .nodes import Consumer, Node, Producer, Transform

logger = logging.getLogger("queueflow")


@dataclass
class Pipeline:
    """
    Spec + runtime (MVP):
    - Se construye con >> / <<
    - Se ejecuta con `with pipeline:` o `pipeline.start()`
    """
    nodes: Tuple[Node, ...]
    backend: Optional[QueueBackend] = None

    _run: Optional["_PipelineRun"] = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if len(self.nodes) == 0:
            raise ValueError("Pipeline vacío.")
        if len(self.nodes) == 1:
            raise ValueError("Pipeline debe tener al menos 2 nodos para conectar (producer->consumer, etc.).")

    def _resolve_backend(self) -> QueueBackend:
        if self.backend is not None:
            return self.backend
        backend = current_backend()
        if backend is None:
            raise RuntimeError(
                "No hay backend activo. Usa BackendScope(backend) o pasa backend=... al Pipeline."
            )
        return backend

    def __rshift__(self, other: Union[Node, Pipeline]) -> Pipeline:
        if isinstance(other, Pipeline):
            return Pipeline(self.nodes + other.nodes, backend=self.backend or other.backend)
        return Pipeline(self.nodes + (other,), backend=self.backend)

    def __lshift__(self, other: Union[Node, Pipeline]) -> Pipeline:
        # pipeline << X  ==  X -> pipeline
        if isinstance(other, Pipeline):
            return Pipeline(other.nodes + self.nodes, backend=other.backend or self.backend)
        return Pipeline((other,) + self.nodes, backend=self.backend)

    def __rrshift__(self, other: Node) -> Pipeline:
        return Pipeline((other,)) >> self

    def __rlshift__(self, other: Node) -> Pipeline:
        return self << other

    def start(self) -> Pipeline:
        if self._run is not None:
            raise RuntimeError("Pipeline ya está en ejecución.")
        self._run = _PipelineRun(self.nodes, backend=self._resolve_backend())
        self._run.start()
        return self

    def stop(self) -> None:
        if self._run is not None:
            self._run.stop()

    def join(self, timeout: Optional[float] = None) -> bool:
        if self._run is None:
            return True
        return self._run.join(timeout=timeout)

    def __enter__(self) -> Pipeline:
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.stop()
            self.join(timeout=2.0)
        finally:
            self._run = None


@dataclass
class _PipelineRun:
    nodes: Sequence[Node]
    backend: QueueBackend

    _stop: threading.Event = field(default_factory=threading.Event)
    _threads: list[threading.Thread] = field(default_factory=list)
    _channels: list[str] = field(default_factory=list)
    _id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def _channel_name(self, left: Node, right: Node) -> str:
        return f"pipe:{self._id}:{left.name}->{right.name}"

    def start(self) -> None:
        # 1) Crear canales
        for left, right in zip(self.nodes, self.nodes[1:]):
            ch = self.backend.create_channel(self._channel_name(left, right))
            self._channels.append(ch)

        # 2) Crear threads por nodo
        for idx, node in enumerate(self.nodes):
            in_ch = self._channels[idx - 1] if idx > 0 else None
            out_ch = self._channels[idx] if idx < len(self._channels) else None
            t = threading.Thread(
                target=self._run_node,
                name=f"queueflow-{self._id}-{idx}-{node.name}",
                args=(node, in_ch, out_ch),
                daemon=True,
            )
            self._threads.append(t)

        # 3) Arranque: consumidores/transformers primero; productor al final para evitar pérdidas en backends no durables
        # (En este MVP en memoria no es crítico, pero es buena práctica de orquestación.)
        for t in self._threads[1:]:
            t.start()
        self._threads[0].start()

    def stop(self) -> None:
        self._stop.set()
        # Desbloqueo "best effort": publicar EOS en todos los canales
        for ch in self._channels:
            try:
                self.backend.publish(ch, EOS)
            except Exception:
                logger.exception("Error publicando EOS en stop() para canal %s", ch)

    def join(self, timeout: Optional[float] = None) -> bool:
        ok = True
        for t in self._threads:
            t.join(timeout=timeout)
            ok = ok and (not t.is_alive())
        return ok

    def _run_node(self, node: Node, in_ch: Optional[str], out_ch: Optional[str]) -> None:
        try:
            if isinstance(node, Producer):
                self._run_producer(node, out_ch)
            elif isinstance(node, Transform):
                self._run_transform(node, in_ch, out_ch)
            elif isinstance(node, Consumer):
                self._run_consumer(node, in_ch)
            else:
                raise TypeError(f"Tipo de nodo no soportado: {type(node)!r}")
        except Exception:
            logger.exception("Fallo ejecutando nodo %s", node.name)
            self._stop.set()
            # Propagar finalización para no dejar colgados a los siguientes
            if out_ch is not None:
                try:
                    self.backend.publish(out_ch, EOS)
                except Exception:
                    pass

    def _run_producer(self, node: Producer, out_ch: Optional[str]) -> None:
        if out_ch is None:
            raise RuntimeError("Producer requiere canal de salida.")
        for msg in node.source():
            if self._stop.is_set():
                break
            self.backend.publish(out_ch, msg)
        self.backend.publish(out_ch, EOS)

    def _run_transform(self, node: Transform, in_ch: Optional[str], out_ch: Optional[str]) -> None:
        if in_ch is None or out_ch is None:
            raise RuntimeError("Transform requiere canal de entrada y salida.")
        sub = self.backend.subscribe(in_ch, stop=self._stop)
        for msg in sub:
            if msg is EOS:
                self.backend.publish(out_ch, EOS)
                break
            if self._stop.is_set():
                break
            self.backend.publish(out_ch, node.fn(msg))

    def _run_consumer(self, node: Consumer, in_ch: Optional[str]) -> None:
        if in_ch is None:
            raise RuntimeError("Consumer requiere canal de entrada.")
        sub = self.backend.subscribe(in_ch, stop=self._stop)
        for msg in sub:
            if msg is EOS:
                break
            if self._stop.is_set():
                break
            node.fn(msg)
