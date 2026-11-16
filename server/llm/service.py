# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/service.py – Llamadas asíncronas al modelo, sin bloquear la partida.
"""Puente entre los hilos del servidor (``threading``) y ``asyncio``.

Un bucle ``asyncio`` vive en un hilo propio; ``request`` encola la
llamada con ``run_coroutine_threadsafe`` y vuelve de inmediato.  El
resultado llega por *callback* (``None`` si falló).  Controles:

* tiempo máximo por llamada (``wait_for``) y 2 llamadas simultáneas;
* presupuesto de llamadas por partida y caché LRU de respuestas;
* cortacircuitos: tras 3 fallos seguidos se pausa 60 s;
* las claves nunca se registran en los logs.
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import OrderedDict

from server.llm.config import LLMConfig, load_config
from server.llm.providers import make_provider

log = logging.getLogger(__name__)
_MAX_CONCURRENT, _CACHE_SIZE = 2, 128
_FAILS_TO_OPEN, _OPEN_SECONDS = 3, 60.0


class LLMService:
    def __init__(self, config: LLMConfig | None = None, provider=None) -> None:
        self.config = config or load_config()
        self._provider = provider
        if provider is None and self.config.enabled:
            try:
                self._provider = make_provider(self.config)
            except Exception as exc:  # SDK no instalado o clave mal formada
                log.warning("IA generativa desactivada: %s", type(exc).__name__)
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._sem: asyncio.Semaphore | None = None
        self._cache: OrderedDict = OrderedDict()
        self._calls = self._fails = 0
        self._open_until = 0.0

    # ── Estado ──────────────────────────────────────────────────────

    @property
    def enabled(self) -> bool:
        return self._provider is not None

    @property
    def provider_name(self) -> str:
        return getattr(self._provider, "name", "none")

    def status(self) -> dict:
        """Datos públicos (sin claves) para la interfaz."""
        return {"enabled": self.enabled, "provider": self.provider_name,
                "model": self.config.model if self.enabled else ""}

    def new_game(self) -> None:
        with self._lock:
            self._calls = 0

    # ── Solicitudes ─────────────────────────────────────────────────

    def request(self, system: str, prompt: str, on_done, *, cache_key=None,
                max_tokens: int = 512, transform=None) -> bool:
        """Pide un texto al modelo sin bloquear.

        Devuelve ``False`` (sin llamar a *on_done*) si la IA no está
        disponible ahora: el llamador usa su texto de respaldo.  Si
        devuelve ``True``, *on_done(texto | None)* se invoca después.
        """
        if not self.enabled:
            return False
        with self._lock:
            if cache_key is not None and cache_key in self._cache:
                self._cache.move_to_end(cache_key)
                cached = self._cache[cache_key]
            else:
                cached = None
                if time.monotonic() < self._open_until \
                        or self._calls >= self.config.max_calls:
                    return False
                self._calls += 1
        if cached is not None:
            on_done(cached)
            return True
        coro = self._run(system, prompt, on_done, cache_key, max_tokens,
                         transform)
        asyncio.run_coroutine_threadsafe(coro, self._ensure_loop())
        return True

    async def _run(self, system, prompt, on_done, cache_key, max_tokens,
                   transform) -> None:
        text = None
        try:
            async with self._sem:
                raw = await asyncio.wait_for(
                    self._provider.generate(system, prompt, max_tokens),
                    timeout=self.config.timeout_s)
            text = transform(raw) if transform else (raw or None)
            self._record(ok=True)
        except Exception as exc:  # red, timeout, modelo inexistente, cuota…
            self._record(ok=False)
            detail = str(exc).replace(self.config.api_key or "\0", "***")[:160]
            log.warning("IA generativa (%s) falló: %s %s", self.provider_name,
                        type(exc).__name__, detail)
        if text and cache_key is not None:
            with self._lock:
                self._cache[cache_key] = text
                while len(self._cache) > _CACHE_SIZE:
                    self._cache.popitem(last=False)
        try:
            on_done(text)
        except Exception:
            log.exception("Error entregando la respuesta de la IA")

    def _record(self, ok: bool) -> None:
        with self._lock:
            self._fails = 0 if ok else self._fails + 1
            if self._fails >= _FAILS_TO_OPEN:
                self._fails = 0
                self._open_until = time.monotonic() + _OPEN_SECONDS

    # ── Bucle asyncio en su propio hilo ─────────────────────────────

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        with self._lock:
            if self._loop is None:
                ready = threading.Event()

                def runner() -> None:
                    self._loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(self._loop)
                    self._sem = asyncio.Semaphore(_MAX_CONCURRENT)
                    ready.set()
                    self._loop.run_forever()

                threading.Thread(target=runner, daemon=True,
                                 name="llm-asyncio").start()
                ready.wait()
            return self._loop

    def close(self) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
