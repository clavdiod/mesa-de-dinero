import json
from datetime import date, timedelta

import numpy as np

from mesa.agentes import beta as B

N = 400
FECHAS = [(date(2025, 1, 1) + timedelta(days=k)).isoformat() for k in range(N)]
RM = np.random.default_rng(1).normal(0.0004, 0.01, N - 1)


def _serie(b, ruido=0.0):
    r = b * RM + np.random.default_rng(2).normal(0, 1, N - 1) * ruido
    return [[f, float(c)] for f, c in zip(FECHAS, np.concatenate([[100], 100 * np.cumprod(1 + r)]))]


SER = {"SPY": _serie(1), "NVDA": _serie(2), "KO": _serie(0.5), "BRK-B": _serie(1)}
PRE = {"NVDA": {"ultimo": 100, "grupo": "cedears"}, "KO": {"ultimo": 50, "grupo": "cedears"}, "BRKB": {"ultimo": 10, "grupo": "cedears"},
       "YPFD": {"ultimo": 9, "grupo": "acciones"}, "NUEVO": {"ultimo": 5, "grupo": "cedears"}, "NVDAD": {"ultimo": 0.07, "grupo": "cedears"}}
baja = lambda s: SER.get(s, [])


def test_beta_da_lo_que_tiene_que_dar():
    spy = dict(map(tuple, SER["SPY"]))
    assert abs(B.beta(SER["SPY"], spy) - 1) < 1e-9 and abs(B.beta(SER["NVDA"], spy) - 2) < 1e-6
    assert B.beta(SER["NVDA"][:100], spy) is None


def test_peor_caida():
    c = [100] * 200 + [120, 60, 90, 110, 80] + [130] * 5
    r = B.peor_caida([[f, x] for f, x in zip(FECHAS, c)])
    assert r["pct"] == -50.0 and (r["desde"], r["hasta"]) == (FECHAS[200], FECHAS[201])


def test_cartera_pondera_por_valor_y_deja_afuera_lo_argentino():
    c = [{"ticker": "NVDA", "cantidad": 10}, {"ticker": "KO", "cantidad": 20}, {"ticker": "YPFD", "cantidad": 999}]
    r = B.calcular(c, PRE, baja)
    assert r["beta"] == 1.25 and r["n"] == 2 and r["faltan"] == [] and "YPFD" not in r["papeles"]
    assert "beta 1,25" in r["linea"] and "bajar cerca de 12%" in r["linea"]
    q = r["reciente"]
    assert abs(q["mercado"] + q["propio"] - q["tuyos"]) < 0.11


def test_linea_en_dolares_se_valua_como_la_de_pesos():
    r = B.calcular([{"ticker": "NVDAD", "cantidad": 10}, {"ticker": "KO", "cantidad": 20}], PRE, baja)
    assert r["beta"] == 1.25


def test_lo_que_falta_se_nombra_y_no_se_supone():
    r = B.calcular([{"ticker": "NVDA", "cantidad": 1}, {"ticker": "NUEVO", "cantidad": 1}, {"ticker": "KO"}], PRE, baja)
    assert r["beta"] == 2.0 and r["faltan"] == ["KO", "NUEVO"] and "KO, NUEVO" in r["linea"]
    viejo = {**SER, "KO": SER["KO"][:-30]}
    assert B.calcular([{"ticker": "KO", "cantidad": 1}], PRE, lambda s: viejo.get(s, []))["faltan"] == ["KO"]
    assert B.calcular([{"ticker": "YPFD", "cantidad": 1}], PRE, baja) is None
    assert B.calcular([{"ticker": "KO", "cantidad": 1}], PRE, lambda s: []) is None


def test_no_toca_nada_de_la_revision(monkeypatch, capsys):
    inf = {"texto": "t", "lineas": ["l"], "corto": "c", "urgente": False, "papeles": [{"ticker": "NVDA", "de": "cartera", "linea": "x"}, {"ticker": "KO", "de": "lista"}]}
    antes = json.dumps(inf)
    c = [{"ticker": "NVDA", "cantidad": 1}, {"ticker": "KO", "cantidad": 1}]
    r = B.agregar(inf, c, {"precios": PRE}, baja)
    assert json.dumps(inf) == antes and all(r[k] == inf[k] for k in ("texto", "lineas", "corto", "urgente"))
    assert "beta 2,00" in r["papeles"][0]["beta"] and r["papeles"][1] == inf["papeles"][1] and r["beta"]["linea"]
    json.dumps(r)
    assert "NVDA" not in capsys.readouterr().out            # el log es público

    def falla(s):
        raise RuntimeError("NVDA")
    assert B.agregar(inf, c, {"precios": PRE}, falla) == inf and "NVDA" not in capsys.readouterr().out
    monkeypatch.setattr(B, "config", lambda: {})
    assert B.agregar(inf, c, {"precios": PRE}, baja) is inf
