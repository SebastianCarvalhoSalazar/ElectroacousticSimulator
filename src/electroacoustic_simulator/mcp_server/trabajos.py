"""Trabajos en segundo plano del servidor MCP (trayectoria completa de la matriz 8 × 8).

El SDK de MCP 2.3 no implementa la extensión ``io.modelcontextprotocol/tasks``; por eso el servidor expone un par
iniciar/consultar con identificadores opacos que emite él mismo (UUID v4), como recomienda la especificación
2026-07-28 para el estado entre llamadas ("Stateful Tools"). Los trabajos viven en la memoria del proceso: se pierden
si el servidor se reinicia, y caducan ``VIDA_S`` segundos después de terminar. La consulta puede esperar hasta que
el trabajo termine (con un plazo máximo), para que un agente no tenga que sondear muchas veces.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

VIDA_S = 3600.0  # un trabajo terminado se conserva una hora


@dataclass
class Trabajo:
    id: str
    tipo: str
    parametros: dict[str, Any]
    estado: str = "en_curso"  # en_curso | completado | fallido
    hechos: int = 0
    total: int = 0
    inicio: float = field(default_factory=time.time)
    fin: float | None = None
    resultado: Any = None
    error: str | None = None
    listo: threading.Event = field(default_factory=threading.Event, repr=False)

    def esperar(self, segundos: float) -> None:
        """Bloquea hasta que el trabajo termine o pasen ``segundos`` (lo que ocurra antes)."""
        if segundos > 0:
            self.listo.wait(segundos)


class Trabajos:
    """Registro de trabajos con un solo trabajo en curso a la vez (el cálculo usa todos los núcleos de NumPy)."""

    def __init__(self, vida_s: float = VIDA_S):
        self.vida_s = vida_s
        self._t: dict[str, Trabajo] = {}
        self._lock = threading.Lock()

    def _purgar(self) -> None:
        ahora = time.time()
        for k in [k for k, t in self._t.items() if t.fin is not None and ahora - t.fin > self.vida_s]:
            del self._t[k]

    def en_curso(self, tipo: str, parametros: dict[str, Any]) -> Trabajo | None:
        with self._lock:
            return next((t for t in self._t.values()
                         if t.estado == "en_curso" and t.tipo == tipo and t.parametros == parametros), None)

    def iniciar(self, tipo: str, parametros: dict[str, Any], fn: Callable[[Callable[[int, int], None]], Any]) -> Trabajo:
        with self._lock:
            self._purgar()
            t = Trabajo(id=uuid.uuid4().hex, tipo=tipo, parametros=dict(parametros))
            self._t[t.id] = t

        def progreso(k: int, n: int) -> None:
            t.hechos, t.total = k, n

        def correr() -> None:
            try:
                t.resultado = fn(progreso)
                t.estado = "completado"
            except Exception as e:  # noqa: BLE001 — el error se informa en la consulta, no se pierde en el hilo
                t.error, t.estado = f"{type(e).__name__}: {e}", "fallido"
            finally:
                t.fin = time.time()
                t.listo.set()

        threading.Thread(target=correr, name=f"trabajo-{t.id[:8]}", daemon=True).start()
        return t

    def obtener(self, id_trabajo: str) -> Trabajo | None:
        with self._lock:
            self._purgar()
            return self._t.get(id_trabajo)
