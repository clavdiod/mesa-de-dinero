"""22/12: el sello "habilidad probada" no se regala por contar días seguidos como casos distintos."""
import random
from datetime import date, timedelta

from mesa.nucleo.registro import habilidad


def _agente(rng, ruedas, ventaja=0.0, cambia=0.0):
    """Señales diarias en 5 papeles que se mueven juntos, medidas a 10 ruedas. ventaja: % por rueda a favor."""
    pasos = []
    for _ in range(ruedas + 10):
        m = rng.gauss(0, 1.4)
        pasos.append([m + rng.gauss(0, 1.8) for _ in range(5)])
    out, d, s = {}, date(2026, 7, 6), rng.choice([-1, 1])
    for i in range(ruedas):
        while d.weekday() >= 5:
            d += timedelta(days=1)
        if rng.random() < cambia:
            s = rng.choice([-1, 1])
        out[d.isoformat()] = [5, sum(s * sum(p[k] for p in pasos[i:i + 10]) + 10 * ventaja for k in range(5))]
        d += timedelta(days=1)
    return {"dias10": out}


def _sellos(n=400, **kw):
    rng = random.Random(7)
    return sum(habilidad(_agente(rng, **kw))["etiqueta"] == "probada" for _ in range(n)) / n


def test_al_azar_casi_nunca_saca_el_sello():
    for ruedas in (40, 120):
        for cambia in (0.0, 0.1, 1.0):  # siempre igual, sostiene ~10 ruedas, cambia todos los días
            assert _sellos(ruedas=ruedas, cambia=cambia) <= 0.03


def test_el_que_acierta_de_verdad_lo_consigue():
    assert _sellos(ruedas=120, ventaja=0.8) >= 0.8


def test_pocas_semanas_no_alcanzan():
    h = habilidad(_agente(random.Random(1), 25, ventaja=5))
    assert h["etiqueta"] == "sin_datos" and h["t"] is None
    assert habilidad({"10": {"casos": 300, "aciertos": 250}})["etiqueta"] == "sin_datos"
    assert habilidad({})["etiqueta"] == "sin_datos"


def test_el_que_erra_queda_marcado():
    assert habilidad(_agente(random.Random(3), 120, ventaja=-2))["etiqueta"] == "mala"
