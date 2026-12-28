"""28/12: el Aprendiz en sombra. Mide contra el grupo, no se puede retocar lo anotado y nadie de la mesa lo usa."""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from mesa.agentes import aprendiz as AP

FE = [(date(2027, 1, 4) + timedelta(days=i)).isoformat() for i in range(100)]


def _c(**k): return {"fecha": FE[0], "elegidos": ["A"], "grupo": ["A", "B"], **k}


def test_mide_desde_el_dia_siguiente_hasta_60_ruedas_de_la_senal():
    a = [50.0] + [100.0] * 59 + [130.0] + [999.0] * 39  # antes de comprar y después del plazo no cuentan
    P = {"A": a, "B": [10.0] * 100}
    m = AP.medir(_c(), FE, P, P)
    assert m["cerrada"] and m["ruedas"] == 60 and m["elegidos"] == 30 and m["grupo"] == 15 and m["neto"] == 13.8
    corto = {k: v[:11] for k, v in P.items()}
    assert AP.medir(_c(), FE[:11], corto, corto) == {"fecha": FE[0], "ruedas": 10, "cerrada": False, "elegidos": 0.0, "grupo": 0.0, "neto": -1.2, "sin_precio": []}
    assert AP.medir(_c(), FE[:1], P, P) is None


def test_avisa_si_un_elegido_se_quedo_sin_precio():
    P = {"A": [10.0] * 100, "B": [10.0] * 100}
    assert AP.medir(_c(elegidos=["A", "Z"], grupo=["A", "B", "Z"]), FE, P, P)["sin_precio"] == ["Z"]


def test_semanas_y_semaforo():
    a = [100 * 1.01 ** i for i in range(100)]
    P = {"A": a, "B": [10.0] * 100}
    s = AP.semanas([_c()], FE, P)
    assert len(s) == 11 and s[0] == pytest.approx(5.101 / 2 - .1, abs=.01)  # solo mientras la anotación está viva
    assert AP.semanas([], FE, P) == []
    assert AP.semaforo([5.0] * 3)["estado"] == "pronto"
    assert AP.semaforo([1, 1.2, .8, 1.1, .9, 1, 1.3, .7])["estado"] == "buena"
    assert AP.semaforo([-1, -1.2, -.8, -1.1, -.9, -1, -1.3, -.7])["estado"] == "mala"
    assert AP.semaforo([1, -1, 1, -1, 1, -1, 1, -1])["estado"] == "suerte"


def test_lineas_dicen_que_no_es_recomendacion():
    inf = {"grupos": {"bonos": {"ultima": {"elegidos": ["AL30"]}, "medidas": [{"neto": -1.2}], "semaforo": AP.semaforo([])}}}
    ls = AP.lineas(inf)
    assert "AL30" in ls[0] and "-1,2%" in ls[0] and "muy pronto" in ls[0] and "no son recomendaciones" in ls[-1]
    assert AP.lineas(None) == [] and AP.lineas({"grupos": {}}) == []


def test_ningun_agente_lo_lee():
    usan = {p.name for p in Path("mesa").rglob("*.py") if "aprendiz/informe" in p.read_text(encoding="utf-8") or "import aprendiz" in p.read_text(encoding="utf-8")}
    assert usan == {"cierre.py", "informe_semanal.py"}


def _guion():
    pytest.importorskip("pandas"); pytest.importorskip("sklearn")
    from scripts import aprendiz_sombra as S
    return S


def test_no_se_puede_cambiar_lo_anotado_en_la_semana(tmp_path):
    S = _guion()
    assert S.anotar(tmp_path, "bonos", "2027-01-07", ["AL30"], ["AL30", "GD30"], 1)
    assert not S.anotar(tmp_path, "bonos", "2027-01-08", ["GD30"], ["AL30", "GD30"], 1)
    assert S.anotar(tmp_path, "bonos", "2027-01-15", ["GD30"], ["AL30", "GD30"], 1)
    assert [json.loads(p.read_text())["elegidos"] for p in sorted((tmp_path / "anotaciones").iterdir())] == [["AL30"], ["GD30"]]


def test_pagos_de_bonos_coinciden_con_los_de_la_mesa():
    S = _guion(); import yaml
    cfg = yaml.safe_load(Path("config/bonos_flujos.yaml").read_text(encoding="utf-8"))
    for t in S.BONOS:
        p = dict(S.pagos(t, date(2027, 6, 1)))
        for q in cfg["bonos"][cfg["equivalentes"].get(t, t)]["flujos"]:
            if q["fecha"] in ("2027-01-09",):
                assert p[q["fecha"]] == pytest.approx(q["interes"] + (q.get("amortizacion") or 0), abs=.01), t


def test_un_pago_no_parece_caida():
    S = _guion()
    v = [{"fecha": f, "apertura": c, "maximo": c, "minimo": c, "cierre": c, "volumen": 1} for f, c in (("2027-01-06", 60.), ("2027-01-07", 60.), ("2027-01-08", 52.), ("2027-01-11", 52.))]
    o = S.con_pagos(v, [("2027-01-09", 8.0)], date(2027, 1, 12))
    assert [round(x["c"], 6) for x in o] == [60, 60, 60, 60]
    assert S.con_pagos(v[:2], [("2027-01-09", 8.0)], date(2027, 1, 8))[-1]["c"] == 60
