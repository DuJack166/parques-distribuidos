# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/conftest.py – Las pruebas usan SQLite en memoria (no tocan data/ ni
# una DATABASE_URL real) y un hash de PIN rápido.
import os

os.environ["STATS_DB_PATH"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
os.environ["PIN_HASH_ITERATIONS"] = "1000"
