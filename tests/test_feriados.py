"""04/12 (Clau): martes 8 de diciembre de 2026 no hay rueda. 26/12: el lunes 7 (día no laborable) sí hubo, según BYMA e IOL."""
from datetime import date

from mesa.nucleo import reloj
from mesa.nucleo.almacen import AlmacenLocal


def test_8_de_diciembre_sin_mercado_aunque_el_almacen_no_los_tenga(tmp_path):
    a = AlmacenLocal(str(tmp_path))
    a.put("ref/feriados_2026", ["2026-11-23"])  # como estaba cargado antes del aviso
    assert reloj.es_dia_habil(date(2026, 12, 4), a)
    assert reloj.es_dia_habil(date(2026, 12, 7), a)
    assert not reloj.es_dia_habil(date(2026, 12, 8), a)
    assert reloj.es_dia_habil(date(2026, 12, 9), a)
    # quedan guardados para el reloj del Worker, que lee del almacén
    assert {"2026-12-08", "2026-11-23"} <= set(a.get("ref/feriados_2026"))


def test_pagos_y_liquidaciones_saltean_el_martes_8():
    from mesa.agentes.renta_fija import liquidacion
    from mesa.datos.cobros import _habil
    assert reloj.siguiente_habil(date(2026, 12, 5)) == date(2026, 12, 7)
    assert _habil(date(2026, 12, 8)) == date(2026, 12, 9)
    assert liquidacion(date(2026, 12, 7)) == date(2026, 12, 9)  # lunes 7: T+1 es el miércoles 9
    assert reloj.siguiente_habil(date(2026, 12, 10)) == date(2026, 12, 10)


def test_racha_de_stops_no_cuenta_feriados_como_rueda():
    from mesa.nucleo.protecciones import _ruedas_atras
    assert _ruedas_atras(date(2026, 12, 9), 2) == ["2026-12-09", "2026-12-07"]


def test_fin_de_anio_sin_rueda_hasta_el_lunes_4(tmp_path):
    """29/12 (Clau): jueves 31/12 y viernes 1/1 no hay operaciones."""
    from mesa.agentes.renta_fija import liquidacion
    a = AlmacenLocal(str(tmp_path))
    a.put("ref/feriados_2026", ["2026-12-08"])
    a.put("ref/feriados_2027", ["2027-02-08"])
    assert reloj.es_dia_habil(date(2026, 12, 30), a)
    assert not reloj.es_dia_habil(date(2026, 12, 31), a) and not reloj.es_dia_habil(date(2027, 1, 1), a)
    assert reloj.es_dia_habil(date(2027, 1, 4), a)
    assert liquidacion(date(2026, 12, 30)) == date(2027, 1, 4)
