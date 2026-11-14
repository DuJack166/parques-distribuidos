# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_sync_external.py – Tests para fetch_external_atomic_time y Berkeley.
"""
Cubre:
  - fetch_external_atomic_time retorna float > 0 (con fallback).
  - calculate_offsets devuelve offsets correctos.
"""
from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from server.sync_berkeley import fetch_external_atomic_time, calculate_offsets


# ─── fetch_external_atomic_time ─────────────────────────────────────

class TestFetchExternalTime:
    """Verifica que fetch_external_atomic_time funciona con fallback."""

    def test_returns_float(self):
        """Siempre devuelve un float."""
        result = fetch_external_atomic_time()
        assert isinstance(result, float)

    def test_returns_positive(self):
        """El timestamp es positivo."""
        result = fetch_external_atomic_time()
        assert result > 0

    def test_returns_reasonable_epoch(self):
        """El timestamp está en rango razonable (año 2020+)."""
        result = fetch_external_atomic_time()
        # 1577836800 = 2020-01-01 UTC
        assert result > 1_577_836_800

    def test_fallback_on_network_error(self):
        """Si falla la red, cae a time.time()."""
        with patch("server.sync_berkeley._query_ntp",
                   side_effect=OSError("sin red")), \
             patch("server.sync_berkeley.urllib.request.urlopen",
                   side_effect=Exception("sin red")):
            before = time.time()
            result = fetch_external_atomic_time()
            after = time.time()
        assert before <= result <= after

    def test_fallback_on_bad_json(self):
        """Si la respuesta no es JSON válido, cae a fallback."""
        from unittest.mock import MagicMock
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"not json"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        with patch("server.sync_berkeley._query_ntp",
                   side_effect=OSError("sin red")), \
             patch("server.sync_berkeley.urllib.request.urlopen",
                   return_value=mock_resp):
            result = fetch_external_atomic_time()
        assert isinstance(result, float)
        assert result > 0


# ─── get_master_time: fuentes en orden ──────────────────────────────

class TestMasterTimeSources:
    """NTP time.aws.com → pool.ntp.org → HTTP worldtimeapi → local."""

    def test_aws_ntp_first(self):
        from server.sync_berkeley import get_master_time
        with patch("server.sync_berkeley._query_ntp",
                   return_value=1_800_000_000.5) as q:
            t, src = get_master_time()
        assert t == 1_800_000_000.5
        assert src == "NTP time.aws.com"
        q.assert_called_once()

    def test_pool_ntp_when_aws_fails(self):
        from server.sync_berkeley import get_master_time

        def fake(host, timeout=1.0):
            if host == "time.aws.com":
                raise OSError("timeout")
            return 1_800_000_001.0
        with patch("server.sync_berkeley._query_ntp", side_effect=fake):
            t, src = get_master_time()
        assert src == "NTP pool.ntp.org" and t == 1_800_000_001.0

    def test_http_when_ntp_fails(self):
        from unittest.mock import MagicMock
        from server.sync_berkeley import get_master_time
        resp = MagicMock()
        resp.read.return_value = (b'{"unixtime": 1800000002, '
                                  b'"utc_datetime": "2027-01-15T08:00:02.250000+00:00"}')
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        with patch("server.sync_berkeley._query_ntp", side_effect=OSError), \
             patch("server.sync_berkeley.urllib.request.urlopen",
                   return_value=resp):
            t, src = get_master_time()
        assert src == "HTTP worldtimeapi.org"
        assert t == pytest.approx(1_800_000_002.25)

    def test_local_fallback_source(self):
        from server.sync_berkeley import get_master_time, FALLBACK_SOURCE
        with patch("server.sync_berkeley._query_ntp", side_effect=OSError), \
             patch("server.sync_berkeley.urllib.request.urlopen",
                   side_effect=OSError):
            t, src = get_master_time()
        assert src == FALLBACK_SOURCE and t > 1_577_836_800

    def test_ntp_packet_parsing(self):
        """_query_ntp decodifica el Transmit Timestamp (epoch 1900)."""
        import struct
        from unittest.mock import MagicMock
        from server.sync_berkeley import _query_ntp
        secs = 1_800_000_000 + 2_208_988_800
        reply = bytes(40) + struct.pack("!II", secs, 2**31)
        sock = MagicMock()
        sock.recvfrom.return_value = (reply, ("1.2.3.4", 123))
        sock.__enter__ = lambda s: s
        sock.__exit__ = MagicMock(return_value=False)
        with patch("server.sync_berkeley.socket.socket", return_value=sock):
            t = _query_ntp("time.aws.com")
        assert t == pytest.approx(1_800_000_000.5, abs=0.05)


# ─── calculate_offsets ──────────────────────────────────────────────

class TestCalculateOffsets:
    """Verifica el algoritmo de Berkeley."""

    def test_single_client(self):
        offsets = calculate_offsets(100.0, {"c1": 102.0})
        avg = (100.0 + 102.0) / 2  # 101.0
        assert offsets["server"] == pytest.approx(avg - 100.0)
        assert offsets["c1"] == pytest.approx(avg - 102.0)

    def test_two_clients(self):
        offsets = calculate_offsets(100.0, {"c1": 98.0, "c2": 105.0})
        avg = (100.0 + 98.0 + 105.0) / 3
        assert offsets["server"] == pytest.approx(avg - 100.0)
        assert offsets["c1"] == pytest.approx(avg - 98.0)
        assert offsets["c2"] == pytest.approx(avg - 105.0)

    def test_identical_clocks_zero_offset(self):
        offsets = calculate_offsets(50.0, {"c1": 50.0})
        assert offsets["server"] == pytest.approx(0.0)
        assert offsets["c1"] == pytest.approx(0.0)

    def test_sum_of_offsets_is_zero(self):
        """La suma de todos los offsets debe ser ~0."""
        offsets = calculate_offsets(100.0, {"c1": 90.0, "c2": 110.0})
        total = sum(offsets.values())
        assert total == pytest.approx(0.0)

