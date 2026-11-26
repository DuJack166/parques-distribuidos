# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_llm_service.py – IA generativa: configuración, respaldo, errores y filtros.
"""Sin red: los proveedores se sustituyen por dobles de prueba."""
from __future__ import annotations

import asyncio
import threading
from unittest.mock import patch

import pytest

from server.llm import guard
from server.llm.config import DEFAULT_MODELS, LLMConfig, load_config
from server.llm.providers import GeminiProvider, OpenAIProvider, make_provider
from server.llm.service import LLMService

KEY = "sk-test-SECRETA-123"
CFG = LLMConfig("gemini", "modelo-x", KEY, timeout_s=0.3, max_calls=50)


class FakeProvider:
    name = "gemini"

    def __init__(self, reply="La jugada asegura tu ficha.", delay=0.0, error=None):
        self.reply, self.delay, self.error, self.calls = reply, delay, error, []

    async def generate(self, system, prompt, max_tokens):
        self.calls.append((system, prompt, max_tokens))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.reply


def ask(service, **kw):
    """Hace una solicitud y espera el callback.  → (aceptada, texto)."""
    done, box = threading.Event(), []
    ok = service.request("sistema", kw.pop("prompt", "datos"),
                         lambda t: (box.append(t), done.set()), **kw)
    if ok:
        assert done.wait(3), "el callback no llegó"
    return ok, (box[0] if box else None)


class TestConfig:
    def test_disabled_without_keys(self):
        cfg = load_config({})
        assert cfg.provider == "none" and not cfg.enabled

    def test_auto_prefers_gemini_then_openai(self):
        both = load_config({"GEMINI_API_KEY": "g", "OPENAI_API_KEY": "o"})
        assert (both.provider, both.model) == ("gemini", DEFAULT_MODELS["gemini"])
        only = load_config({"OPENAI_API_KEY": "o"})
        assert (only.provider, only.model) == ("openai", DEFAULT_MODELS["openai"])

    def test_explicit_provider_and_model(self):
        cfg = load_config({"AI_PROVIDER": "openai", "AI_MODEL": "mi-modelo",
                           "OPENAI_API_KEY": "o", "GEMINI_API_KEY": "g",
                           "AI_TIMEOUT_S": "2.5", "AI_MAX_CALLS": "7"})
        assert (cfg.provider, cfg.model, cfg.timeout_s, cfg.max_calls) == \
            ("openai", "mi-modelo", 2.5, 7)

    @pytest.mark.parametrize("env", [
        {"AI_PROVIDER": "gemini"},                          # sin clave
        {"AI_PROVIDER": "none", "GEMINI_API_KEY": "g"},     # apagada a propósito
        {"AI_PROVIDER": "otro", "GEMINI_API_KEY": "g"}])
    def test_falls_back_to_none(self, env):
        assert not load_config(env).enabled

    def test_key_is_never_shown_in_repr(self):
        assert KEY not in repr(CFG) and KEY not in str(CFG)

    def test_thinking_level_depends_on_model(self):
        assert load_config({"GEMINI_API_KEY": "g"}).thinking == "minimal"
        cfg = load_config({"GEMINI_API_KEY": "g", "AI_MODEL": "gemini-3.8-flash"})
        assert cfg.thinking == "low"   # ese modelo no admite «minimal»


class TestService:
    def test_disabled_service_rejects_immediately(self):
        service = LLMService(LLMConfig())
        assert not service.enabled and ask(service) == (False, None)
        assert service.status() == {"enabled": False, "provider": "none", "model": ""}

    def test_success_and_cache(self):
        fake = FakeProvider()
        service = LLMService(CFG, fake)
        assert ask(service, cache_key="k") == (True, fake.reply)
        assert ask(service, cache_key="k") == (True, fake.reply)
        assert len(fake.calls) == 1            # la segunda salió de la caché
        assert service.status()["provider"] == "gemini"

    def test_timeout_gives_none(self):
        service = LLMService(CFG, FakeProvider(delay=2.0))
        assert ask(service) == (True, None)

    @pytest.mark.parametrize("error", [RuntimeError("404 model not found"),
                                       ConnectionError("sin red"), ValueError("x")])
    def test_provider_errors_give_none(self, error):
        service = LLMService(CFG, FakeProvider(error=error))
        assert ask(service) == (True, None)

    def test_transform_can_reject_the_text(self):
        service = LLMService(CFG, FakeProvider())
        assert ask(service, transform=lambda t: None) == (True, None)

    def test_circuit_breaker_after_three_failures(self):
        service = LLMService(CFG, FakeProvider(error=RuntimeError("caído")))
        for _ in range(3):
            assert ask(service) == (True, None)
        assert ask(service) == (False, None)   # pausa: respaldo inmediato

    def test_budget_per_game(self):
        fake = FakeProvider()
        service = LLMService(LLMConfig("gemini", "m", KEY, 0.3, max_calls=2), fake)
        assert ask(service)[0] and ask(service)[0]
        assert ask(service) == (False, None)
        service.new_game()
        assert ask(service)[0]

    def test_api_key_is_not_logged(self, caplog):
        service = LLMService(CFG, FakeProvider(error=RuntimeError(f"bad key {KEY}")))
        with caplog.at_level("WARNING"):
            ask(service)
        assert caplog.text and KEY not in caplog.text

    def test_missing_sdk_disables_instead_of_crashing(self):
        with patch("server.llm.service.make_provider", side_effect=ImportError("sdk")):
            assert not LLMService(CFG).enabled


class TestProviders:
    def test_disabled_config_has_no_provider(self):
        assert make_provider(LLMConfig()) is None

    def test_gemini_request_shape(self):
        seen = {}

        class Interactions:
            async def create(self, **kw):
                seen.update(kw)
                return type("R", (), {"output_text": "hola"})()

        prov = object.__new__(GeminiProvider)
        prov._cfg = CFG
        prov._client = type("C", (), {"aio": type("A", (), {"interactions": Interactions()})()})()
        assert asyncio.run(prov.generate("sis", "datos", 300)) == "hola"
        assert seen["model"] == "modelo-x" and seen["system_instruction"] == "sis"
        assert seen["generation_config"] == {"thinking_level": "minimal",
                                             "max_output_tokens": 300}
        assert "temperature" not in seen       # los modelos actuales la ignoran

    def test_openai_request_shape(self):
        seen = {}

        class Responses:
            async def create(self, **kw):
                seen.update(kw)
                return type("R", (), {"output_text": "hola"})()

        prov = object.__new__(OpenAIProvider)
        prov._cfg = CFG
        prov._client = type("C", (), {"responses": Responses()})()
        assert asyncio.run(prov.generate("sis", "datos", 300)) == "hola"
        assert (seen["instructions"], seen["input"], seen["max_output_tokens"]) == \
            ("sis", "datos", 300)
        assert seen["store"] is False


class TestGuard:
    FACTS = {"consejo": "Usa el 3 para avanzar la ficha 2.",
             "fichas_y_dados": [{"ficha": 2, "dado": 3}]}

    def test_accepts_only_engine_numbers(self):
        ok = "Avanza tu ficha 2 con el 3 y sigue sumando terreno."
        assert guard.check_explanation(ok, self.FACTS) == ok

    @pytest.mark.parametrize("text", [
        "Con esta jugada tienes 75 % de ganar la partida.",     # cifra inventada
        "Mejor mueve la ficha 4 con el 6.",                     # otra jugada
        "Mueve la ficha 2 a la casilla 3.",                     # casilla
        "", "ok"])
    def test_rejects_invented_numbers_or_empty(self, text):
        assert guard.check_explanation(text, self.FACTS) is None

    def test_trims_to_two_sentences_and_plain_text(self):
        text = guard.clean_text("**Uno.**   Dos.\nTres. Cuatro.")
        assert text == "Uno. Dos."

    def test_chat_cleaning(self):
        assert guard.clean_chat("  hola   mira https://x.y/z  ") == "hola mira"
        assert guard.clean_chat("\x00  ") is None
        assert len(guard.clean_chat("a " * 400)) <= 201


def test_prompt_asks_for_why_against_discarded_options():
    """La IA no reescribe el consejo: explica por qué es mejor que las descartadas."""
    from server.llm import prompts
    system = prompts.EXPLAIN_SYSTEM
    assert "POR QUÉ" in system and "otras_opciones" in system and "jugada_elegida" in system
    assert "no propongas una jugada distinta" in system and "no inventes cifras" in system
    text = "Así capturas sin quedar expuesto; mover la ficha 2 con el 3 te dejaría con riesgo alto."
    facts = {"jugada_elegida": {"consejo": "Usa el 5 con la ficha 1 para capturar.",
                                "fichas_y_dados": [{"ficha": 1, "dado": 5}]},
             "otras_opciones": [{"jugada": "el 3 con la ficha 2", "riesgo_despues": "alto"}]}
    assert guard.check_explanation(text, facts) == text        # compara sin repetir la jugada
