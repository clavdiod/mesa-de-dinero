"""04/12 (Clau): lunes 7 y martes 8 de diciembre de 2026 no hay rueda."""
from datetime import date

from mesa.nucleo import reloj
from mesa.nucleo.almacen import AlmacenLocal


def test_7_y_8_de_diciembre_sin_mercado_aunque_el_almacen_no_los_tenga(tmp_path):
    a = AlmacenLocal(str(tmp_path))
    a.put("ref/feriados_2026", ["2026-11-23"])  # como estaba cargado antes del aviso
    assert reloj.es_dia_habil(date(2026, 12, 4), a)
    assert not reloj.es_dia_habil(date(2026, 12, 7), a)
    assert not reloj.es_dia_habil(date(2026, 12, 8), a)
    assert reloj.es_dia_habil(date(2026, 12, 9), a)
    # quedan guardados para el reloj del Worker, que lee del almacén
    assert {"2026-12-07", "2026-12-08", "2026-11-23"} <= set(a.get("ref/feriados_2026"))


def test_pagos_y_liquidaciones_pasan_al_miercoles_9():
    from mesa.agentes.renta_fija import liquidacion
    from mesa.datos.cobros import _habil
    assert reloj.siguiente_habil(date(2026, 12, 5)) == date(2026, 12, 9)
    assert _habil(date(2026, 12, 7)) == date(2026, 12, 9)
    assert liquidacion(date(2026, 12, 4)) == date(2026, 12, 9)  # viernes 4: T+1 es el miércoles 9
    assert reloj.siguiente_habil(date(2026, 12, 10)) == date(2026, 12, 10)


def test_racha_de_stops_no_cuenta_feriados_como_rueda():
    from mesa.nucleo.protecciones import _ruedas_atras
    assert _ruedas_atras(date(2026, 12, 9), 2) == ["2026-12-09", "2026-12-04"]
