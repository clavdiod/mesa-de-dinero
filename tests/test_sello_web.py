"""Fuente y hora real de cada precio (web/sello.js y ronda.origen_precio)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from mesa.ronda import origen_precio

SELLO = Path(__file__).resolve().parents[1] / "web" / "sello.js"


def _js(expr):
    if not shutil.which("node"):
        pytest.skip("sin node")
    r = subprocess.run(["node", "-e", f"const s=require({json.dumps(str(SELLO))});console.log(JSON.stringify({expr}))"], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def _p(operado, hora="14:05", fuente="IOL"):
    q = json.dumps({"ultimo": 100, "fuente": fuente, "operado": operado})
    return _js(f"s.selloPrecio({q}, {{fecha:'2026-12-23',hora:'{hora}'}})")


def test_origen_del_precio():
    assert origen_precio({"fecha": "2026-12-23T13:45:51"}) == {"fuente": "IOL", "operado": "2026-12-23T13:45"}
    assert origen_precio({"fuente": "data912"}) == {"fuente": "data912", "operado": None}
    assert origen_precio({"fuente": "data912", "fecha": "2026-12-23T13:45:51"})["fuente"] == "IOL"  # lo refrescó IOL
    assert origen_precio({"fecha": "0001-01-01T00:00:00"})["operado"] is None
    assert origen_precio({"fecha": "2026-12-26"})["operado"] is None  # vencimiento de caución, no es una hora


def test_reciente_y_viejo():
    assert _p("2026-12-23T13:52") == {"txt": "IOL · operó 13:52", "viejo": False}
    assert _p("2026-12-23T13:35")["viejo"] is False          # justo 30 minutos
    assert _p("2026-12-23T11:40") == {"txt": "⏳ IOL · sin operar desde las 11:40", "viejo": True}


def test_otro_dia():
    assert _p("2026-12-22T18:00") == {"txt": "⏳ IOL · sin operar desde el 22/12", "viejo": True}
    assert _p("2026-12-22T18:00", "11:05") == {"txt": "IOL · cierre del 22/12", "viejo": False}


def test_despues_del_cierre():
    assert _p("2026-12-23T18:00", "18:10")["txt"] == "IOL · cierre de hoy"
    assert _p("2026-12-23T16:58", "19:00") == {"txt": "IOL · operó 16:58", "viejo": False}


def test_sin_hora_no_inventa():
    assert _p(None, fuente="data912")["txt"] == "data912 · sin hora del último precio"
    assert "sin hora" in _p("2026-12-24T10:00")["txt"]       # hora imposible
    assert _js("s.selloPrecio({ultimo:5}, {fecha:'2026-12-23',hora:'14:05'})") is None  # ronda vieja sin el dato
    assert _js("s.selloPrecio(undefined, {})") is None


def test_indicadores():
    f = lambda x: _js(f"s.selloFecha('BCRA', {json.dumps(x)}, '2026-12-23')")
    assert f("2026-12-18") == "BCRA · 18/12"
    assert f("2026-12-23") == "BCRA · hoy"
    assert f("2026-12-23T16:58:00.000Z") == "BCRA · hoy 13:58"
    assert f("2026-12-24T01:30:00Z") == "BCRA · hoy 22:30"   # en Londres ya es mañana
    assert f(None) == "BCRA · sin fecha"
