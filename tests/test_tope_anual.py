"""29/12/2026 (Clau): cuánto lleva en el año sobre toda su plata y cuánto falta para el tope. Solo informa."""
import json

import pytest

from mesa.agentes import tope_anual as T


def _pre(**k):
    return {t: {"ultimo": p, "grupo": g} for t, (p, g) in k.items()}


def _c(tk, q, p):
    return {"ticker": tk, "cantidad": q, "precio": p}


CAP = {"monto_ars": 5, "total": {"monto": 1_000_000, "moneda": "ARS", "fecha": "2027-01-04"}}
A100 = _pre(AAA=(100.0, "acciones"))


def _ini(cart=None, pre=A100, cap=CAP, mep=1000, hoy="2027-01-04"):
    return T.actualizar(None, [_c("AAA", 1000, 50)] if cart is None else cart, [], cap, pre, mep, hoy)


def test_arranca_en_cero_aunque_ya_viniera_ganando():
    e = _ini()
    assert e["usd"] == 0 and e["base_usd"] == 1000 and e["invertido_usd"] == 100
    assert "+0,0%" in T.lineas(e)[0][0] and "8,0 puntos" in T.lineas(e)[0][1]


def test_baja_y_correrlo_dos_veces_da_lo_mismo():
    c = [_c("AAA", 1000, 50)]; p = _pre(AAA=(40.0, "acciones"))
    e = T.actualizar(_ini(), c, [], CAP, p, 1000, "2027-01-05")
    assert e["usd"] == pytest.approx(-60) and T.lineas(e)[1] == "aviso" and "2,0 puntos" in T.lineas(e)[0][1]
    d = T.actualizar(e, c, [], CAP, p, 1000, "2027-01-05")
    assert d["usd"] == pytest.approx(-60) and d == e
    f = T.actualizar(e, c, [], CAP, _pre(AAA=(18.0, "acciones")), 1000, "2027-01-06")
    assert T.lineas(f)[1] == "tope" and "vender todo ahí fue lo peor" in T.lineas(f)[0][1]


def test_en_dolares_no_se_deja_enganar_por_la_devaluacion():
    e = T.actualizar(_ini(), [_c("AAA", 1000, 50)], [], CAP, _pre(AAA=(110.0, "acciones")), 1250, "2027-01-05")
    assert e["ars"] == pytest.approx(10_000)
    assert e["usd"] == pytest.approx(110_000 / 1250 - 100_000 / 1000)  # perdió en dólares aunque subió en pesos


def test_compra_venta_parcial_y_compra_y_venta_en_el_medio():
    # compra 100 BBB a 200 (hoy 210), vende 400 AAA a 120, compró y vendió 10 CCC de 50 a 60
    ops = [{"fecha": "2027-01-04", "ticker": "AAA", "cantidad": 400, "precio": 120, "compra": 50}, {"fecha": "2027-01-04", "ticker": "CCC", "cantidad": 10, "precio": 60, "compra": 50}]
    c = [_c("AAA", 600, 50), _c("BBB", 100, 200)]
    e = T.actualizar(_ini(), c, ops, CAP, _pre(AAA=(120.0, "acciones"), BBB=(210.0, "cedears")), 1, "2027-01-05")
    k = .006
    assert e["ars"] == pytest.approx((600 * 120 + 400 * 120 * (1 - k) - 100_000) + (100 * 210 - 100 * 200 * (1 + k)) + (600 * (1 - k) - 500 * (1 + k)))
    f = T.actualizar(e, c, ops, CAP, _pre(AAA=(120.0, "acciones"), BBB=(210.0, "cedears")), 1, "2027-01-06")
    assert f["ars"] == pytest.approx(e["ars"]) and not f["ojo"]  # las ventas no se cuentan dos veces


def test_sumar_a_una_posicion_con_precio_promedio():
    e = T.actualizar(_ini(), [_c("AAA", 1500, (1000 * 50 + 500 * 98) / 1500)], [], CAP, A100, 1, "2027-01-05")
    assert e["ars"] == pytest.approx(500 * 100 - 500 * 98 * 1.006)


def test_lo_dudoso_se_nombra_y_no_mueve_la_cuenta():
    e = T.actualizar(_ini(), [_c("VIEJA", 100, 20)], [], CAP, _pre(AAA=(130.0, "acciones"), VIEJA=(90.0, "cedears")), 1000, "2027-01-05")
    assert e["ojo"] == {"sin_venta": ["AAA"], "desde_hoy": ["VIEJA"]} and e["ars"] == pytest.approx(30_000)  # lo que subió hasta que salió, sí
    r = T.actualizar(_ini(), [_c("AAA", 1000, 50)], [], CAP, _pre(AAA=(10.0, "acciones")), 1000, "2027-01-05")
    assert r["usd"] == 0 and r["ojo"] == {"raro": ["AAA"]}


def test_sin_precio_espera_y_despues_lo_cuenta_entero():
    c = [_c("AAA", 1000, 50)]
    e = T.actualizar(_ini(), c, [], CAP, _pre(ZZZ=(1.0, "acciones")), 1000, "2027-01-05")
    assert e["usd"] == 0 and e["ojo"] == {"sin_precio": ["AAA"]}
    f = T.actualizar(e, c, [], CAP, _pre(AAA=(90.0, "acciones")), 1000, "2027-01-06")
    assert f["usd"] == pytest.approx(-10) and not f["ojo"]
    assert T.actualizar(f, c, [], CAP, A100, None, "2027-01-07") is f  # sin MEP no se mueve


def test_cargar_de_nuevo_el_total_no_borra_la_perdida():
    c = [_c("AAA", 1000, 50)]; p = _pre(AAA=(40.0, "acciones"))
    e = T.actualizar(_ini(), c, [], CAP, p, 1000, "2027-01-05")                       # -60 sobre 1.000
    n = {"total": {"monto": 1440, "moneda": "USD", "fecha": "2027-01-06"}}            # tenía 940 y agregó 500
    f = T.actualizar(e, c, [], n, p, 1000, "2027-01-06")
    assert f["usd"] == pytest.approx(-60) and f["base_usd"] == pytest.approx(1500) and "-4,0%" in T.lineas(f)[0][0]


def test_anio_nuevo_arranca_de_cero_con_lo_que_quedo():
    c = [_c("AAA", 1000, 50)]; e = _ini(hoy="2026-12-30")
    f = T.actualizar(e, c, [], CAP, _pre(AAA=(90.0, "acciones")), 1000, "2027-01-04")
    assert f["usd"] == 0 and f["base_usd"] == pytest.approx(990) and f["desde"] == "2027-01-04" and f["anios"][0]["usd"] == -10
    assert T.actualizar(f, c, [], CAP, _pre(AAA=(90.0, "acciones")), 1000, "2027-01-04") == f


def test_bonos_cada_100_y_lineas_en_dolares():
    pre = _pre(AL30=(90_000.0, "soberanos"), AL30D=(70.0, "soberanos"), KO=(20_000.0, "cedears"), KOD=(15.0, "cedears"))
    e = _ini([_c("AL30", 100, 80_000), _c("AL30D", 100, 60), _c("KOD", 2, 10)], pre)
    assert e["invertido_usd"] == pytest.approx(90 + 70 + 30) and e["acciones_usd"] == 30


def test_sin_total_lo_pide_y_total_viejo_avisa():
    assert "cargá tu plata total" in T.lineas(_ini(cap={}))[0][0]
    assert any("actualizala" in x for x in T.lineas(_ini(cap={"total": {"monto": 50, "moneda": "USD"}}))[0])


def test_solo_informa(almacen, monkeypatch, capsys):
    almacen.put("usuario/capital", CAP); inf = {"texto": "t", "lineas": ["l"], "corto": "c", "papeles": []}
    est = {"precios": A100, "indicadores": {"mep_al30": 1000}}; c = [_c("AAA", 1000, 50)]
    x = T.agregar(almacen, inf, c, est, "2027-01-04", guardar=False)
    assert {k: x[k] for k in inf} == inf and x["tope_anual"]["lineas"] and almacen.get(T.CLAVE) is None
    T.agregar(almacen, inf, c, est, "2027-01-04"); json.dumps(almacen.get(T.CLAVE))
    assert T.agregar(almacen, inf, [None, {"ticker": 5}], {"precios": 7, "indicadores": {"mep_al30": 1}}, "2027-01-05") == inf
    assert "AAA" not in capsys.readouterr().out
    monkeypatch.setattr(T, "config", lambda: {}); assert T.agregar(almacen, inf, c, est, "2027-01-05") is inf
