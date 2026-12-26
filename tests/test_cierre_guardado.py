"""22/12: el cierre se cortaba a los 20 min sin guardar velas (Nasdaq colgado). Pruebas del arreglo."""
from datetime import date

import pytest
import requests

from mesa import cierre
from mesa.datos import byma, eventos, gratis
from mesa.datos.cache import CacheHistorico
from mesa.nucleo import http
from mesa.nucleo.almacen import AlmacenLocal


def _v(f, c):
    return {"fecha": f, "apertura": c, "maximo": c, "minimo": c, "cierre": c, "volumen": 10}


@pytest.fixture(autouse=True)
def _sin_red_byma(monkeypatch):
    monkeypatch.setattr(byma, "historial", lambda *_: [])


def _cache(tmp_path, tks=("CGPA2",)):
    a = AlmacenLocal(tmp_path)
    c = CacheHistorico(a)
    for tk in tks:
        c.agregar(tk, [_v("2026-12-15", 1395.0), _v("2026-12-16", 1395.0), _v("2026-12-22", 1500.0)])
    c.guardar()
    return a, c


def test_completa_solo_lo_que_falta(tmp_path, monkeypatch):
    a, c = _cache(tmp_path)
    monkeypatch.setattr(cierre, "es_dia_habil", lambda d, *_: d.weekday() < 5)
    monkeypatch.setattr(gratis, "data912_historial", lambda *_: [
        _v("2026-12-16", 9.0), _v("2026-12-17", 1345.0), _v("2026-12-18", 1420.0), _v("2026-12-21", 1495.0), _v("2026-12-22", 9.0)])
    r = cierre.completar_ruedas(c, {"CGPA2": {"grupo": "acciones", "ultimo": 1500.0}}, date(2026, 12, 22))
    assert r == {"papeles": 1, "ruedas": 3}
    c.guardar()
    v = {x["fecha"]: x["cierre"] for x in CacheHistorico(a).velas("CGPA2")}
    assert v == {"2026-12-15": 1395.0, "2026-12-16": 1395.0, "2026-12-17": 1345.0, "2026-12-18": 1420.0,
                 "2026-12-21": 1495.0, "2026-12-22": 1500.0}


def test_no_mezcla_otra_escala_y_respeta_el_tope(tmp_path, monkeypatch):
    _, c = _cache(tmp_path)
    monkeypatch.setattr(cierre, "es_dia_habil", lambda d, *_: d.weekday() < 5)
    monkeypatch.setattr(gratis, "data912_historial", lambda *_: [_v("2026-12-17", 13.4)])
    p = {"CGPA2": {"grupo": "acciones", "ultimo": 1500.0}}
    assert cierre.completar_ruedas(c, p, date(2026, 12, 22))["ruedas"] == 0
    monkeypatch.setattr(gratis, "data912_historial", lambda *_: pytest.fail("no debía pedir"))
    assert cierre.completar_ruedas(c, p, date(2026, 12, 22), limite_seg=-1)["ruedas"] == 0


def test_calendario_corta_si_nasdaq_no_contesta(monkeypatch):
    http._CAIDOS.clear()
    pedidos = []

    def lento(self, *a, **k):
        pedidos.append(1)
        raise requests.exceptions.ReadTimeout("timed out")
    monkeypatch.setattr(requests.Session, "request", lento)
    with pytest.raises(RuntimeError):
        eventos.eeuu({"AAPL"}, date(2026, 12, 22), 21)
    assert len(pedidos) == 1
    http._CAIDOS.clear()


def test_historial_eeuu_saltea_nasdaq_tras_tres_demoras(monkeypatch):
    monkeypatch.setitem(gratis._DEMORAS_NASDAQ, "n", 0)
    urls = []

    def lento(url, **k):
        urls.append(url)
        raise requests.exceptions.ReadTimeout("timed out")
    monkeypatch.setattr(gratis._S_RAPIDA, "get", lento)
    for _ in range(6):
        gratis.precios_eeuu("AAPL")
    assert sum("nasdaq" in u for u in urls) == 3
