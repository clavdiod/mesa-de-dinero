"""26/12: ruedas guardadas con los precios del día anterior (panel atrasado) y huecos que data912 no cubre."""
import json
from datetime import date

from mesa import cierre
from mesa.datos import byma, gratis, reparar
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import AlmacenLocal
from mesa.nucleo.config import RAIZ


def _v(f, o, h, l, c, v=100):
    return {"fecha": f, "apertura": o, "maximo": h, "minimo": l, "cierre": c, "volumen": v}


def _t(o, h, l, c, v, g="cedears"):
    return {"simbolo": "NVDA", "grupo": g, "apertura": o, "maximo": h, "minimo": l, "ultimo": c, "volumen": v}


def test_caso_real_nvda_24_11(tmp_path):
    c = CacheHistorico(AlmacenLocal(tmp_path))
    c.agregar("NVDA", [_v("2026-11-20", 10330, 10580, 9610, 9615)])
    d = date(2026, 11, 24)
    assert c.vela_del_dia(_t(10330, 10580, 9350, 9530, 0), d) is None      # panel atrasado: mínimo y cierre apenas distintos
    assert c.vela_del_dia(_t(10330, 10580, 9350, 9530, None, "acciones"), d) is None
    assert c.vela_del_dia(_t(11700, 12000, 11210, 11610, 3310688), d)["cierre"] == 11610
    assert c.vela_del_dia(_t(100, 101, 99, 100, None, "ons"), d) is not None  # ONs (data912): sigue como antes


def test_hueco_que_data912_no_tiene_sale_de_byma(tmp_path, monkeypatch):
    c = CacheHistorico(AlmacenLocal(tmp_path))
    c.agregar("ASML", [_v(f"2026-12-{d}", 200, 210, 190, 205) for d in (11, 14, 15, 16, 22)])
    monkeypatch.setattr(cierre, "es_dia_habil", lambda d, *_: d.weekday() < 5 and d >= date(2026, 12, 11))
    monkeypatch.setattr(gratis, "data912_historial", lambda *_: [])
    # BYMA viene ajustada por dividendos (la mitad en este ejemplo) y el 21 no operó
    monkeypatch.setattr(byma, "historial", lambda *_: [_v(f"2026-12-{d}", 100, 105, 95, 102) for d in (11, 14, 15, 16, 17, 18, 22)]
                        + [_v("2026-12-21", 100, 100, 100, 100, 0)])
    r = cierre.completar_ruedas(c, {"ASML": {"grupo": "cedears", "ultimo": 205}}, date(2026, 12, 23))
    v = {x["fecha"]: x for x in c.velas("ASML")}
    assert r == {"papeles": 1, "ruedas": 2} and v["2026-12-17"]["cierre"] == 204 and "2026-12-21" not in v


def test_sin_ruedas_para_comparar_no_se_mezcla():
    assert byma.en_escala([_v("2026-12-17", 100, 105, 95, 102)], [_v("2026-12-16", 200, 210, 190, 205)]) == {}


def test_corte_de_dividendo_justo_ahi_no_se_adivina():
    g = [_v(f"2026-11-{d}", 103, 103, 103, 103) for d in (17, 18, 19, 20)] + [_v(f"2026-12-0{d}", 100, 100, 100, 100) for d in (1, 2, 3, 4)]
    b = [_v(v["fecha"], 100, 100, 100, 100) for v in g] + [_v("2026-11-25", 100, 100, 100, 100)]
    assert "2026-11-25" not in byma.en_escala(b, g) and "2026-11-19" in byma.en_escala(b, g)


def test_reparar_repetir_y_deshacer(tmp_path):
    a = AlmacenLocal(tmp_path)
    c = CacheHistorico(a)
    c.agregar("AA", [_v("2026-11-20", 1, 1, 1, 1), _v("2026-11-24", 1, 1, 1, 1, 0), _v("2026-11-26", 2, 2, 2, 2, 0), _v("2026-11-27", 3, 3, 3, 3)])
    c.guardar()
    antes = json.dumps(a.get("cache/lote/A"), sort_keys=True)
    plan = {"ruedas": [{"t": "AA", "f": "2026-11-24", "de": [1, 1, 1, 1, 0], "a": [1.5, 1.5, 1.5, 1.5, 50]},
                       {"t": "AA", "f": "2026-11-25", "de": None, "a": [2, 2.2, 1.8, 2.1, 60]},
                       {"t": "AA", "f": "2026-11-26", "de": [2, 2, 2, 2, 0], "a": None},
                       {"t": "AA", "f": "2026-11-27", "de": [9, 9, 9, 9, 0], "a": [8, 8, 8, 8, 1]}]}  # cambió: no se toca
    assert reparar.aplicar(CacheHistorico(a), plan, "x") == {"cambiadas": 3, "salteadas": 1}
    assert [(v["fecha"][-2:], v["cierre"]) for v in CacheHistorico(a).velas("AA")] == [("20", 1), ("24", 1.5), ("25", 2.1), ("27", 3)]
    assert reparar.aplicar(CacheHistorico(a), plan, "x")["cambiadas"] == 0
    assert reparar.deshacer(CacheHistorico(a), "x")["vueltas_atras"] == 3
    assert json.dumps(a.get("cache/lote/A"), sort_keys=True) == antes


def test_plan_revisado_es_coherente():
    p = json.loads((RAIZ / "config" / "reparacion_ruedas_2026-12-26.json").read_text(encoding="utf-8"))["ruedas"]
    assert len({(r["t"], r["f"]) for r in p}) == len(p)
    for r in p:
        assert "2026-11-12" <= r["f"] <= "2026-12-24" and (r["de"] or r["a"])
        assert r["de"] is None or not r["de"][4]                       # solo se pisan ruedas sin volumen
        if r["a"]:
            o, h, l, c, v = r["a"]
            assert l > 0 and v > 0 and l <= h * 1.001


def test_dividendo_de_dias_antes_no_impide_completar():
    """28/12, ACWI: cortó el 15/12 y los huecos son del 17 al 21. Las ruedas vecinas (16 y 22) tienen la misma escala: va."""
    g = [_v(f"2026-12-{d}", 100.72, 102, 99, 101) for d in (10, 11, 14)] + [_v(f"2026-12-{d}", 100, 102, 99, 101) for d in (15, 16, 22, 23)]
    b = [_v(f"2026-12-{d}", 100, *(round(x / 1.0072, 6) for x in (102, 99, 101))) for d in (10, 11, 14)] \
        + [_v(f"2026-12-{d}", 100, 102, 99, 101) for d in (15, 16, 17, 18, 21, 22, 23)]
    r = byma.en_escala(b, g)
    assert all(r[f"2026-12-{d}"]["cierre"] == 101 for d in (17, 18, 21))


def test_falta_un_lado_no_se_completa():
    g = [_v(f"2026-12-{d}", 100, 102, 99, 101) for d in (21, 22, 23, 24)]
    assert "2026-12-28" not in byma.en_escala(g + [_v("2026-12-28", 100, 102, 99, 101)], g)


def test_plan_28_12_solo_agrega():
    p = json.loads((RAIZ / "config" / "reparacion_ruedas_2026-12-28.json").read_text(encoding="utf-8"))["ruedas"]
    assert len(p) == len({(r["t"], r["f"]) for r in p}) == 104
    for r in p:
        o, h, l, c, v = r["a"]
        assert r["de"] is None and 0 < l <= min(o, c) and max(o, c) <= h and v > 0
