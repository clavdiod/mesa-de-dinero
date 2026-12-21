"""21/12/2026: la alerta 'objetivo fuera del rango normal de un mes' no frena las compras grandes (el objetivo lo arma la
propia revisión); las demás alertas y la entrada cara siguen frenando."""
from types import SimpleNamespace

from mesa.agentes import ficha_frio, revision_compra, estructura


class _Alm:
    def get(self, k):
        return None


def _ctx():
    vel = [{"fecha": f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", "cierre": 100.0, "maximo": 102.0, "minimo": 98.0, "volumen": 1000}
           for i in range(200)]
    t = {"ultimo": 100.0, "compra": 99.9, "venta": 100.0, "variacion": 3.0}
    return SimpleNamespace(titulo=lambda tk: t, cache=SimpleNamespace(velas=lambda tk: vel), hora="13:00")


def _revisar(monkeypatch, ficha):
    monkeypatch.setattr(ficha_frio, "ficha", lambda *a, **k: dict(ficha))
    monkeypatch.setattr(ficha_frio, "texto", lambda f: "")
    monkeypatch.setattr(estructura, "leer", lambda *a, **k: {})
    return revision_compra.revisar(_ctx(), _Alm(), {"ticker": "CGPA2 (compra grande)", "texto": "x"})


def test_solo_objetivo_fuera_del_rango_entra(monkeypatch):
    r = _revisar(monkeypatch, {"veredicto": "dudosos", "alertas": [ficha_frio.OBJ_FUERA_RANGO], "entrada_cara": []})
    assert r["entrar"] is True and r["motivos"] == []


def test_otra_alerta_sigue_frenando(monkeypatch):
    r = _revisar(monkeypatch, {"veredicto": "en contra", "entrada_cara": [],
                               "alertas": [ficha_frio.OBJ_FUERA_RANGO, "el caso típico terminó en -13,3% a un mes"]})
    assert r["entrar"] is False
    assert "-13,3%" in r["motivos"][0] and ficha_frio.OBJ_FUERA_RANGO not in r["motivos"][0]


def test_entrada_cara_sigue_frenando(monkeypatch):
    r = _revisar(monkeypatch, {"veredicto": "cara", "alertas": [ficha_frio.OBJ_FUERA_RANGO], "entrada_cara": ["no paga el riesgo"]})
    assert r["entrar"] is False
