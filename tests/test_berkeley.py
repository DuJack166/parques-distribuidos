# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_berkeley.py – Pruebas unitarias para el Algoritmo de Berkeley (sync_berkeley.py)
"""
Verifica:
  - Cálculo correcto del promedio de desfase de tiempo.
  - Offsets individuales devueltos a cada cliente.
  - Casos borde: un solo cliente, todos sincronizados, desfases negativos.
"""

import pytest
from server.sync_berkeley import calculate_offsets


# ─── Helpers ────────────────────────────────────────────────────────

class TestCalculateOffsets:
    """Pruebas para calculate_offsets(server_time, client_times)."""

    # 1. Caso básico: dos clientes con desfases positivos
    def test_two_clients_positive_drift(self):
        server_time = 100.0
        client_times = {"c1": 105.0, "c2": 110.0}
        # Tiempos: server=100, c1=105, c2=110
        # Promedio = (100 + 105 + 110) / 3 = 105.0
        # offset_server = 105 - 100 = +5
        # offset_c1     = 105 - 105 =  0
        # offset_c2     = 105 - 110 = -5
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(5.0)
        assert offsets["c1"] == pytest.approx(0.0)
        assert offsets["c2"] == pytest.approx(-5.0)

    # 2. Caso con desfases negativos (clientes atrasados)
    def test_clients_behind_server(self):
        server_time = 200.0
        client_times = {"c1": 190.0, "c2": 195.0}
        # Promedio = (200 + 190 + 195) / 3 = 195.0
        # offset_server = 195 - 200 = -5
        # offset_c1     = 195 - 190 = +5
        # offset_c2     = 195 - 195 =  0
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(-5.0)
        assert offsets["c1"] == pytest.approx(5.0)
        assert offsets["c2"] == pytest.approx(0.0)

    # 3. Todos los relojes ya están sincronizados
    def test_all_clocks_synchronized(self):
        server_time = 50.0
        client_times = {"c1": 50.0, "c2": 50.0, "c3": 50.0}
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(0.0)
        for cid in ("c1", "c2", "c3"):
            assert offsets[cid] == pytest.approx(0.0)

    # 4. Un solo cliente
    def test_single_client(self):
        server_time = 100.0
        client_times = {"c1": 120.0}
        # Promedio = (100 + 120) / 2 = 110
        # offset_server = 110 - 100 = +10
        # offset_c1     = 110 - 120 = -10
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(10.0)
        assert offsets["c1"] == pytest.approx(-10.0)

    # 5. Cuatro clientes (máximo de partida)
    def test_four_clients(self):
        server_time = 1000.0
        client_times = {"c1": 1002.0, "c2": 998.0, "c3": 1004.0, "c4": 996.0}
        # Promedio = (1000 + 1002 + 998 + 1004 + 996) / 5 = 5000 / 5 = 1000.0
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(0.0)
        assert offsets["c1"] == pytest.approx(-2.0)
        assert offsets["c2"] == pytest.approx(2.0)
        assert offsets["c3"] == pytest.approx(-4.0)
        assert offsets["c4"] == pytest.approx(4.0)

    # 6. Desfases con decimales fraccionarios
    def test_fractional_drifts(self):
        server_time = 100.0
        client_times = {"c1": 100.5, "c2": 101.0}
        # Promedio = (100 + 100.5 + 101) / 3 = 301.5 / 3 = 100.5
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(0.5)
        assert offsets["c1"] == pytest.approx(0.0)
        assert offsets["c2"] == pytest.approx(-0.5)

    # 7. La función retorna exactamente las claves esperadas
    def test_keys_include_server_and_all_clients(self):
        server_time = 10.0
        client_times = {"alpha": 12.0, "beta": 8.0}
        offsets = calculate_offsets(server_time, client_times)

        expected_keys = {"server", "alpha", "beta"}
        assert set(offsets.keys()) == expected_keys

    # 8. Sin clientes → solo debe haber offset del servidor (0)
    def test_no_clients(self):
        server_time = 42.0
        client_times = {}
        # Promedio = 42 / 1 = 42 → offset server = 0
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(0.0)
        assert len(offsets) == 1

    # 9. Desfases grandes
    def test_large_drifts(self):
        server_time = 0.0
        client_times = {"c1": 3600.0}  # 1 hora de diferencia
        # Promedio = (0 + 3600) / 2 = 1800
        offsets = calculate_offsets(server_time, client_times)

        assert offsets["server"] == pytest.approx(1800.0)
        assert offsets["c1"] == pytest.approx(-1800.0)

