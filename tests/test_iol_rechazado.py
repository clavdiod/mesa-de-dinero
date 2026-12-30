"""30/12/2026 12:30: IOL contestó 403 al inicio de sesión, no hubo precios y la mesa no pudo revisar la cartera."""
from types import SimpleNamespace

import pytest

from mesa import ronda
from mesa.datos import gratis, iol as modulo
from mesa.nucleo import faltantes


class _Consumo:
    n = 0

    def anotar(self, tipo, n=1):
        self.n += n

    def puede_consultar(self, n=1):
        return True


class _Sesion:
    def __init__(self, codigos):
        self.codigos, self.posts = list(codigos), 0

    def post(self, *a, **kw):
        self.posts += 1
        c = self.codigos.pop(0) if len(self.codigos) > 1 else self.codigos[0]
        return SimpleNamespace(ok=c == 200, status_code=c, json=lambda: {"access_token": "x", "expires_in": 900})

    def get(self, *a, **kw):
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                               json=lambda: {"titulos": [{"simbolo": "GGAL", "ultimoPrecio": 5440, "fechaHora": "2026-12-30T12:34:00"}]})


def _iol(monkeypatch, codigos):
    monkeypatch.setattr(modulo.time, "sleep", lambda s: None)
    i = modulo.IOL(_Consumo(), "u", "c")
    i.s = _Sesion(codigos)
    return i


def test_rechazo_pasajero_se_reintenta(monkeypatch):
    i = _iol(monkeypatch, [403, 200])
    assert i.panel("Acciones", "Merval")[0]["ultimo"] == 5440
    assert i.s.posts == 2


def test_si_sigue_rechazando_no_insiste_ni_gasta_cupo(monkeypatch):
    i = _iol(monkeypatch, [403])
    for _ in range(5):
        with pytest.raises(modulo.IOLRechazado):
            i.panel("Acciones", "Merval")
    assert i.s.posts == 3 and i.consumo.n == 1


def test_clave_mala_no_se_reintenta(monkeypatch):
    i = _iol(monkeypatch, [401])
    with pytest.raises(modulo.IOLRechazado):
        i.panel("Acciones", "Merval")
    assert i.s.posts == 1


FILAS = {"acciones": [{"simbolo": "GGAL", "ultimo": 5440.0, "fuente": "data912"}],
         "cedears": [{"simbolo": "NVDA", "ultimo": 11000.0, "fuente": "data912"}]}


def _paneles(monkeypatch, i, **kw):
    monkeypatch.setattr(gratis, "data912", lambda g: [dict(x) for x in FILAS.get(g, [])])
    return ronda.cargar_paneles(i, i.consumo, {}, False, **kw)


def test_ronda_usa_respaldo_y_revisa_la_cartera(monkeypatch):
    p = _paneles(monkeypatch, _iol(monkeypatch, [403]), respaldo=True)
    assert [t["simbolo"] for t in p["acciones"]] == ["GGAL"] and [t["simbolo"] for t in p["cedears"]] == ["NVDA"]
    tit = lambda tk: next(({**t, "grupo": g} for g in p for t in p[g] if t["simbolo"] == tk), None)
    cart = [{"ticker": "GGAL", "cantidad": 1}, {"ticker": "NVDA", "cantidad": 1}]
    assert faltantes.sin_precio(cart, tit) == []
    assert faltantes.sin_compras_de_respaldo([{"ticker": "NVDA"}], tit) == []
    q = faltantes.avisar_respaldo({"nivel": "sin_cambios", "texto": "Todo igual."}, cart, tit)
    assert "respaldo" in q["texto"] and q["nivel"] == "sin_cambios"


def test_cierre_no_usa_respaldo(monkeypatch):
    p = _paneles(monkeypatch, _iol(monkeypatch, [403]))
    assert not p.get("acciones") and not p.get("cedears")


def test_con_iol_bien_no_cambia_nada(monkeypatch):
    p = _paneles(monkeypatch, _iol(monkeypatch, [200]), respaldo=True)
    tit = lambda tk: {**p["acciones"][0], "grupo": "acciones"}
    assert all(t.get("fuente") != "data912" for t in p["acciones"])
    assert faltantes.sin_compras_de_respaldo([{"ticker": "GGAL"}], tit) == [{"ticker": "GGAL"}]
    parte = {"texto": "a"}
    assert faltantes.avisar_respaldo(parte, [{"ticker": "GGAL"}], tit) is parte
