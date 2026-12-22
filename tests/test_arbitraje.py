"""22/12/2026: la prima de un CEDEAR no frena la compra, baja el límite al precio arbitrado."""
import pytest

from mesa.agentes import analistas, arbitraje


class Ctx:
    def __init__(self, titulos):
        self.t, self.extra = {x["simbolo"]: x for x in titulos}, {}

    def grupo(self, nombre):
        return [x for x in self.t.values() if x["grupo"] == nombre]

    def titulo(self, tk):
        return self.t.get(tk)


def _ctx(prima_pct=0.0, usd=None, pesos=None):
    """Seis CEDEARs a 1.000 pesos por dólar y KO con la prima pedida."""
    t = []
    for s in ("AAPL", "MSFT", "NVDA", "XOM", "MELI", "AMD"):
        t += [{"simbolo": s, "ultimo": 10000.0, "volumen": 500, "grupo": "cedears"},
              {"simbolo": s + "C", "ultimo": 10.0, "volumen": 500, "grupo": "cedears"}]
    t += [{"simbolo": "KO", "ultimo": 10000.0 * (1 + prima_pct / 100), "volumen": 500, "grupo": "cedears", **(pesos or {})},
          {"simbolo": "KOC", "ultimo": 10.0, "volumen": 500, "grupo": "cedears", **(usd or {})},
          {"simbolo": "GGAL", "ultimo": 10000.0, "volumen": 500, "grupo": "acciones"}]
    ctx = Ctx(t)
    analistas.cedears(ctx)  # el mismo cálculo que corre en la ronda
    return ctx


def _p(entrada, tk="KO", stop=9000.0, objetivo=12000.0, **k):
    return {"ticker": tk, "plan": {"ticker": tk, "lado": "compra", "entrada": entrada, "stop": stop, "objetivo": objetivo}, **k}


def test_en_linea_no_cambia_el_plan():
    p = _p(10020.0)
    r = arbitraje.ajustar(_ctx(0.2), p)
    assert r["plan"] == p["plan"] and not r["arbitraje"]["ajustado"]
    assert "en línea" in r["arbitraje"]["texto"] and "+0,2%" in r["arbitraje"]["texto"]


def test_prima_alta_baja_el_limite_sin_frenar():
    p = _p(10130.0, cantidad_sugerida=10, monto_sugerido=101300, riesgo={"ok": True, "r_neto": 1.4})
    r = arbitraje.ajustar(_ctx(1.3), p)
    assert r["plan"]["entrada"] == pytest.approx(10000, abs=0.01)
    assert (r["plan"]["stop"], r["plan"]["objetivo"]) == (9000.0, 12000.0)
    assert r["plan"]["riesgo_pct"] == 10.0 and r["plan"]["recompensa_pct"] == 20.0
    assert r["riesgo"]["ok"] and r["riesgo"]["r_neto"] == 1.68 and r["plan"]["r_bruto"] == 2.0  # (20-1,2)/(10+1,2)
    assert r["cantidad_sugerida"] == 10 and r["monto_sugerido"] == 100000
    assert r["arbitraje"]["ajustado"] and p["plan"]["entrada"] == 10130.0  # no pisa la original


def test_limite_que_ya_estaba_abajo_no_sube():
    r = arbitraje.ajustar(_ctx(2.0), _p(9800.0))
    assert r["plan"]["entrada"] == 9800.0 and not r["arbitraje"]["ajustado"]


def test_no_deja_el_limite_pegado_al_stop():
    r = arbitraje.ajustar(_ctx(4.0), _p(10400.0, stop=9900.0))
    assert r["plan"]["entrada"] == 10400.0 and "pegado al stop" in r["arbitraje"]["texto"]


@pytest.mark.parametrize("usd,pesos", [
    ({"volumen": 0}, None),                       # la línea en dólares no operó
    ({"compra": 9.0, "venta": 10.0}, None),       # puntas muy abiertas
    ({"compra": 10.4, "venta": 10.45}, None),     # último en dólares viejo
    (None, {"compra": 9900.0, "venta": 9950.0}),  # último en pesos viejo
])
def test_sin_dato_confiable_avisa_y_no_ajusta(usd, pesos):
    r = arbitraje.ajustar(_ctx(3.0, usd, pesos), _p(10300.0))
    assert r["plan"]["entrada"] == 10300.0 and r["arbitraje"]["prima_pct"] is None
    assert "sin dato confiable" in r["arbitraje"]["texto"]


def test_acciones_y_lineas_en_dolares_quedan_igual_pero_amd_si_se_mira():
    ctx = _ctx(3.0)
    for p in (_p(10000.0, "GGAL"), _p(10.0, "KOC", 9.0, 12.0)):
        assert arbitraje.ajustar(ctx, p) == p
    assert arbitraje.ajustar(ctx, _p(10000.0, "AMD"))["arbitraje"]["prima_pct"] == 0


def test_revision_compara_con_y_sin_la_regla():
    from scripts.ver_prima_cedears import fila
    p = arbitraje.ajustar(_ctx(1.3), _p(10130.0, fecha="2026-12-23", seguimiento={"estado": "pendiente"}))
    f = fila(p, 11000.0)   # subió sin tocar el límite: la regla hizo perder la compra
    assert f["con_regla_pct"] == 0.0 and f["sin_regla_pct"] == 8.6
    p["seguimiento"] = {"estado": "abierta", "fecha_entrada": "2026-12-24"}
    f = fila(p, 11000.0)   # tocó el límite: se compró más barato
    assert f["con_regla_pct"] == 10.0 and f["sin_regla_pct"] == 8.6
