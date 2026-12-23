"""22/12: la mesa no dice "sin alarmas" si no pudo revisar, y el tope de riesgo país no se apaga sin el dato."""
import json
from datetime import date

import pytest

from mesa.agentes import auditor, posiciones, proyeccion, riesgo, seguimiento_cartera
from mesa.nucleo import faltantes
from mesa.nucleo.config import RAIZ
from mesa.nucleo.contexto import Contexto
from mesa.nucleo.modelos import Plan

HOY = date(2026, 12, 22)


# ---------- 1) la cartera que no se pudo revisar ----------
def _ronda(almacen, cartera):
    from mesa import ronda
    almacen.put("usuario/cartera", cartera)
    ronda.correr(simular=True, forzar=True)
    return almacen.get("ui/estado")


def _pos(tk):
    px = {t["simbolo"]: t["ultimo"] for v in json.loads((RAIZ / "tests/fixtures/paneles.json").read_text(encoding="utf-8")).values() for t in v}
    return {"ticker": tk, "cantidad": 10, "precio": px.get(tk, 100), "fecha": "2026-12-01"}


def _romper(*a, **k):
    raise ValueError("falla inyectada")


def test_todo_bien_sigue_diciendo_sin_alarmas(almacen):
    p = _ronda(almacen, [_pos("GGAL")])["parte"]
    assert "Lo tuyo, sin alarmas" in p["texto"] and "sin_revisar" not in p and p["titulo"].startswith("✅")


@pytest.mark.parametrize("modulo,funcion", [(seguimiento_cartera, "armar"), (proyeccion, "para_cartera")])
def test_si_falla_un_paso_lo_dice(almacen, monkeypatch, modulo, funcion):
    monkeypatch.setattr(modulo, funcion, _romper)
    p = _ronda(almacen, [_pos("GGAL")])["parte"]
    assert p["sin_revisar"] == ["GGAL"] and "No pude revisar GGAL" in p["texto"]
    assert "sin alarmas" not in p["texto"] and not p["titulo"].startswith("✅")


def test_si_falla_el_veredicto_lo_dice(almacen, monkeypatch):
    from mesa import ronda
    monkeypatch.setattr(ronda, "_veredictos_cartera", _romper)
    assert _ronda(almacen, [_pos("GGAL")])["parte"]["sin_revisar"] == ["GGAL"]


def test_accion_sin_precio_no_es_renta_fija(almacen):
    e = _ronda(almacen, [_pos("GGAL"), _pos("ZZZZ")])
    assert e["parte"]["sin_revisar"] == ["ZZZZ"] and "sin alarmas" not in e["parte"]["texto"]
    assert "Renta fija" not in e["proyeccion_cartera"]["ZZZZ"]["motivo"]


def test_bonos_y_ons_sin_operar_no_molestan():
    cart = [{"ticker": t, "cantidad": 1} for t in ("ON1", "BONO1", "ACC1")]
    prev = {"BONO1": [1, 0, None, None, "bonos"], "ACC1": [1, 0, None, None, "acciones"]}
    assert faltantes.sin_precio(cart, lambda t: None, prev, {"ON1"}) == ["ACC1"]


def test_suena_una_vez_por_papel_y_despues_en_silencio():
    base = {"nivel": "sin_cambios", "hora": "12:00", "titulo": "✅", "texto": "x"}
    p1 = faltantes.marcar_parte(base, ["GGAL"], [])
    p2 = faltantes.marcar_parte(base, ["GGAL"], [p1])
    p3 = faltantes.marcar_parte(base, ["GGAL", "BMA"], [p2, p1])
    assert [p["nivel"] for p in (p1, p2, p3)] == ["novedad", "sin_cambios", "novedad"]
    assert p2["titulo"].startswith("⚠️")
    from mesa.ronda import con_sonido_cada_hora
    assert "sigue andando" not in con_sonido_cada_hora({"silencioso": True, "titulo": p2["titulo"]}, 0, 1e9)["titulo"]


def test_antes_de_las_11_no_suena_y_despues_si():
    base = {"nivel": "sin_cambios", "titulo": "✅", "texto": "x"}
    p1 = faltantes.marcar_parte({**base, "hora": "10:35"}, ["GGAL"], [])
    p2 = faltantes.marcar_parte({**base, "hora": "11:05"}, ["GGAL"], [p1])
    assert p1["nivel"] == "sin_cambios" and p2["nivel"] == "novedad"


def test_un_aviso_mas_importante_no_se_pisa():
    p = faltantes.marcar_parte({"nivel": "atencion", "hora": "12:00", "titulo": "🟢 compra", "texto": "comprar X"}, ["GGAL"], [])
    assert p["nivel"] == "atencion" and p["titulo"] == "🟢 compra" and "GGAL" in p["texto"] and "comprar X" in p["texto"]


# ---------- 2) el tope de riesgo país sin el dato de hoy ----------
def _evaluar(tk, hoy_rp=None, guardado=None):
    t = {"simbolo": tk, "ultimo": 1000, "compra": 999, "venta": 1001, "monto": 1e10, "variacion": 0}
    ctx = Contexto(fecha=HOY, hora="12:00", paneles={"acciones": [t]}, riesgo_pais={"valor": hoy_rp})
    ctx.extra["riesgo_pais_guardado"] = guardado
    return riesgo.evaluar(ctx, Plan(tk, "compra", 1000, 900, 1300, 1.0, "2027-01-20"), {}, set())


def test_riesgo_usa_el_guardado_y_sin_nada_frena():
    assert not _evaluar("BMA", None, {"valor": 969.0, "fecha": "2026-12-21"})["ok"]
    assert not _evaluar("BMA")["ok"]
    assert _evaluar("BMA", None, {"valor": 500.0, "fecha": "2026-12-21"})["ok"]
    assert _evaluar("BMA", 500, {"valor": 969.0, "fecha": "2026-12-21"})["ok"]  # manda el de hoy
    assert _evaluar("TXAR")["ok"]  # al resto no le cambia nada


def test_auditor_y_posiciones_frenan_sin_dato():
    p = {"ticker": "BMA", "plan": {"entrada": 1000, "stop": 900, "objetivo": 1300, "vence": "2027-01-20"}}
    assert any(h["regla"] == "riesgo_pais" and h["grave"] for h in auditor.revisar_propuesta(p, HOY, tope_rp=670))
    assert not any(h["regla"] == "riesgo_pais" for h in auditor.revisar_propuesta(p, HOY, riesgo_pais=500, tope_rp=670))
    assert posiciones.frenos_caida("rebote", "bancos", "acciones", None, 670, None)
    assert not posiciones.frenos_caida("rebote", "energia", "acciones", None, 670, None)


def test_guardado_toma_el_mas_nuevo_y_descarta_viejos(almacen):
    assert faltantes.riesgo_pais_guardado(almacen, HOY) is None
    almacen.put("ref/riesgo_pais_cierre", {"valor": 600, "fecha": "2026-12-01"})
    assert faltantes.riesgo_pais_guardado(almacen, HOY) is None
    almacen.put("ref/riesgo_pais_cierre", {"valor": 969, "fecha": "2026-12-21"})
    almacen.put("macro/series", {"series": {"riesgo_pais": {"2026-12-18": 940.0}}})
    assert faltantes.riesgo_pais_guardado(almacen, HOY) == {"valor": 969.0, "fecha": "2026-12-21"}
