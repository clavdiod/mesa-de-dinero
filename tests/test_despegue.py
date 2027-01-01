"""Despegue sin volumen (1/1/2027): solo informa, y calcula lo mismo que la prueba con la historia."""
import copy
import math
import random
from datetime import date, timedelta
from pathlib import Path

from mesa.agentes import despegue as D

HOY = "2026-12-31"


def dias(n):
    f, out = date.fromisoformat(HOY) - timedelta(days=1), []
    while len(out) < n:
        if f.weekday() < 5:
            out.append(f.isoformat())
        f -= timedelta(days=1)
    return out[::-1]


def panel(suba=0.0, vol=1.0, n=35, ruedas=90):
    r = random.Random(4); fs = dias(ruedas); s = {}
    for k in range(n):
        c, v = 100.0, []
        for i, f in enumerate(fs):
            ult = i >= ruedas - 5
            c *= math.exp(r.gauss(0, .004) + (suba / 5 if k == 0 and ult else 0))
            v.append({"fecha": f, "c": c, "h": c, "l": c, "o": c, "v": (2e6 - 2e4 * k) * math.exp(r.gauss(0, .05)) * (vol if k == 0 and ult else 1)})
        s[f"T{k}"] = v
    return s


def test_sube_mucho_sin_volumen_avisa_y_con_volumen_no():
    a = D.calcular(panel(.15, .5), HOY)["papeles"]["T0"]; b = D.calcular(panel(.15, 2), HOY)["papeles"]["T0"]; c = D.calcular(panel(.03, .5), HOY)["papeles"]["T0"]
    assert a["senal"] and a["despegue_pct"] > 8 and a["volumen_veces"] < 1
    assert not b["senal"] and b["volumen_veces"] > 1 and not c["senal"]


def test_no_mira_hoy_ni_usa_datos_viejos():
    s = panel(); antes = D.calcular(s, HOY); s["T0"].append({"fecha": HOY, "c": 999, "h": 999, "l": 999, "o": 999, "v": 1})
    assert D.calcular(s, HOY) == antes and D.calcular(panel(), "2027-01-20") is None and D.calcular({}, HOY) is None


def test_division_mal_cargada_no_se_informa():
    s = panel()
    for x in s["T0"][-3:]: x["c"] /= 10
    assert "T0" not in D.calcular(s, HOY)["papeles"]


class Almacen(dict):
    def put(self, k, v): self[k] = v


def test_solo_agrega_el_aviso_y_baja_una_vez_por_dia():
    s = panel(.15, .5); n = []; al = Almacen(); dame = lambda: D.del_dia(al, HOY, list(s), lambda t: n.append(t) or s[t])
    ps = [{"ticker": "KO", "cantidad_sugerida": 5}, {"ticker": "T0", "cantidad_sugerida": 7, "plan": {"stop": 9}}, {"ticker": "T1"}]; antes = copy.deepcopy(ps); es = lambda t: t.startswith("T")
    assert D.anotar_todas(ps[:1], es, dame) == ps[:1] and not n
    x = D.anotar_todas(ps, es, dame); D.anotar_todas(ps, es, dame)
    assert len(n) == len(s) and ps == antes and x[0] == ps[0] and x[2] == ps[2]
    assert {k: v for k, v in x[1].items() if k != "despegue"} == ps[1] and "62 de cada 100" in x[1]["despegue"]["texto"]
    assert D.anotar_todas(ps, es, lambda: None) == ps


def test_solo_lo_usa_la_ronda_despues_de_cerrar_la_propuesta():
    usan = [p.name for p in Path("mesa").rglob("*.py") if "import despegue" in p.read_text(encoding="utf-8")]; t = Path("mesa/ronda.py").read_text(encoding="utf-8")
    assert usan == ["ronda.py"] and t.index("auditar_propuestas") < t.index("import despegue") < t.index("reg.nuevas(nuevas)")
