"""23/12: tabla CER (TIR real, duración, desvío contra vecinos) e historia propia."""
from datetime import date

from mesa.agentes import curvas as C
from mesa.datos import macro_ar


def b(tk, dias, tir, vol=1000, precio=100.0):
    return {"ticker": tk, "vence": "2027-01-01", "dias": dias, "precio": precio, "tir_real_pct": tir, "valor_tecnico": 120.0, "volumen": vol}


def por(filas):
    return {f["ticker"]: f for f in filas}


def test_desvio_con_cierres_reales():
    # cierres del 20/11/2026 (IOL): TZXY7 caro contra TZXA7 y TZX27
    f = por(C.tabla_cer([b("TZX27", 218, 2.5577), b("TZXA7", 157, 2.3586), b("TZXY7", 188, 1.6627), b("TZXS7", 310, 5.9351)]))
    assert f["TZXY7"]["desvio"] == -0.8 and f["TZXY7"]["estado"] == "caro"
    assert f["TZXA7"]["desvio"] is None and f["TZXS7"]["desvio"] is None  # las puntas no se comparan


def test_barato_y_duracion():
    f = por(C.tabla_cer([b("A", 100, 5), b("B", 365, 10), b("C", 630, 11)]))
    assert f["B"]["desvio"] == 2.0 and f["B"]["estado"] == "barato" and f["B"]["duracion"] == 0.91


def test_no_operado_y_corto_no_cuentan():
    f = por(C.tabla_cer([b("CORTO", 30, 40), b("A", 100, 5), b("VIEJO", 200, 50, vol=0), b("B", 300, 6), b("C", 500, 7)]))
    assert f["VIEJO"]["opero"] is False and f["VIEJO"]["desvio"] is None and f["CORTO"]["desvio"] is None
    assert f["B"]["desvio"] == 0.0 and f["B"]["estado"] == "normal"


def test_vacia():
    assert C.tabla_cer([]) == [] and C.tabla_cer(None) == []


def test_historia_no_duplica_y_cambio():
    h = C.sumar_historia({}, [b("A", 100, 5), b("V", 100, 5, vol=0)], "2026-12-22")
    assert "V" not in h
    h = C.sumar_historia(h, [b("A", 99, 5.5)], "2026-12-23")
    h = C.sumar_historia(h, [b("A", 99, 5.6)], "2026-12-23")
    assert [x[0] for x in h["A"]] == ["2026-12-22", "2026-12-23"] and h["A"][-1][3] == 5.6
    f = C.tabla_cer([b("A", 99, 5.6)], h, "2026-12-23")[0]
    assert f["cambio_tir"] == 0.6 and f["cambio_desde"] == "2026-12-22"  # contra la rueda anterior, no contra hoy
    assert len(C.sumar_historia(h, [b("A", 98, 5)], "2026-12-24", maximo=2)["A"]) == 2


def test_armar_a_tabla():
    cer = {"2025-01-01": 100.0, "2026-12-01": 200.0}
    bonos = [{"ticker": t, "precio": p, "emision": "2025-02-03", "vence": v, "volumen": 1} for t, p, v in
             (("A", 196.0, "2027-04-30"), ("B", 188.0, "2027-08-31"), ("C", 186.0, "2027-12-15"))]
    r = C.armar(date(2026, 12, 23), {}, [], bonos, cer, [], {}, {})
    t = por(C.tabla_cer(r["cer"]))
    assert abs(t["A"]["tir_real_pct"] - ((200 / 196) ** (365 / 128) - 1) * 100) < 0.01
    assert t["B"]["estado"] == "barato"


def test_bonos_cer_trae_volumen():
    ficha = {"formaAmortizacion": "Al vencimiento, ajustado por CER", "fechaEmision": "2025-01-01", "fechaVencimiento": "2027-03-31", "denominacion": ""}
    assert macro_ar.bonos_cer([{"simbolo": "TZXM7", "ultimo": 240, "volumen": 5}], {"TZXM7": ficha})[0]["volumen"] == 5
