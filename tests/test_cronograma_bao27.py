"""11/12/2026: BAO27 (Munic. Córdoba Serie I, TAMAR). BYMA trae 3 pagos iguales en 2027; el prospecto paga 1/02, 1/04, 1/06 y 1/10."""
from datetime import date

from mesa.agentes import renta_fija as rf
from mesa.datos import bymaeduca as by

BYMA = {"emisor": "MUNIC. CDAD. DE CÓRDOBA", "descripcion": "Serie I - 2025", "moneda": "ARS", "estructura": "Tasa Variable", "indice": "TAMAR",
        "flujos": [{"fecha": "2027-02-01", "interes": 9.029412, "amortizacion": 0.0}, {"fecha": "2027-06-01", "interes": 9.029412, "amortizacion": 0.0},
                   {"fecha": "2027-10-01", "interes": 9.029412, "amortizacion": 100.0}]}


def test_cuatro_pagos_en_2027_con_el_de_abril():
    x = by.corregir("BAO27", BYMA)
    fut = [f for f in x["flujos"] if f["fecha"] >= "2027-01-01"]
    assert [f["fecha"] for f in fut] == ["2027-02-01", "2027-04-01", "2027-06-01", "2027-10-01"]
    # feb y oct cubren 4 meses; abr y jun, 2 (como Bull Market: 8 / 4 / 4 / 8 con la misma tasa)
    r = [f["interes"] for f in fut]
    assert abs(r[0] - 9.029412) < 1e-6 and abs(r[1] - r[0] / 2) < 1e-6 and abs(r[2] - r[0] / 2) < 1e-6 and abs(r[3] - r[0]) < 1e-6
    assert fut[-1]["amortizacion"] == 100.0 and sum(f["amortizacion"] for f in x["flujos"]) == 100.0


def test_tarjeta_tasa_variable_y_frecuencia():
    x = by.corregir("BAO27", BYMA)
    a = rf.analizar("BAO27", 93.5, {**x, "descripcion": "MUNIC. CDAD. DE CÓRDOBA Serie I - 2025"}, date(2026, 12, 14))
    assert a["tasa"] == "variable" and a["tasa_txt"]
    assert a["frecuencia"] == "irregular" and a["pagos_por_anio"] == 4
    assert [f["fecha"] for f in a["cronograma"]] == ["2027-02-01", "2027-04-01", "2027-06-01", "2027-10-01"]


def test_sin_correccion_no_cambia_nada():
    assert by.corregir("XYZ99", BYMA) is BYMA


def test_frecuencias():
    f = lambda *ds: rf.frecuencia([{"fecha": d} for d in ds])
    assert f("2027-02-01", "2027-06-01", "2027-10-01", "2028-02-01") == "cuatrimestral"
    assert f("2027-01-09", "2027-07-09", "2028-01-09", "2028-07-09") == "semestral"
    assert f("2027-03-15", "2027-06-15", "2027-09-15", "2027-12-15") == "trimestral"
    # un primer cupón corto no la vuelve irregular
    assert f("2027-02-01", "2027-03-01", "2027-06-01", "2027-09-01", "2027-12-01") == "trimestral"
