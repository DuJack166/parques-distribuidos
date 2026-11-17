# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/conftest.py – Las pruebas usan SQLite en memoria (no tocan data/ ni
# una DATABASE_URL real) y un hash de contraseña rápido.
import os

os.environ["STATS_DB_PATH"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
os.environ["PASSWORD_HASH_ITERATIONS"] = "1000"
# IA: sin proveedores reales, recomendación calculada en línea y sin pausas
for _var in ("GEMINI_API_KEY", "OPENAI_API_KEY", "AI_MODEL"):
    os.environ.pop(_var, None)
os.environ["AI_PROVIDER"] = "none"
os.environ["AI_INLINE"] = "1"
os.environ["TURN_TIMEOUT_S"] = "0"   # sin límite de turno salvo en test_turn_timeout.py
os.environ["AI_SEARCH_MS"] = "150"
os.environ["BOT_DELAY_MS"] = "0"
os.environ["BOT_CHAT_COOLDOWN_S"] = "0"
