from datetime import date
from mesa.agentes import revision_diaria as rd


class A(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def put(self, k, v):
        self[k] = v


def test_avisa_solo_si_hay_algo():
    a = A({"usuario/cartera": [{"ticker": "CEPU", "precio": 1791, "alertas": [{"tipo": "sube", "nivel": 1850, "moneda": "ARS"}, {"tipo": "baja", "nivel": 1345, "moneda": "ARS"}]}],
           "pronosticos/libreta": [{"ticker": "CEPU", "origen": "mundo", "estado": "se_dio", "fecha_cierre": "2026-11-16", "objetivo_pct": 3.0},
                                   {"ticker": "GGAL", "origen": "mundo", "estado": "fallo", "fecha_cierre": "2026-11-16"}],
           "ui/estado": {"comite": {"pesos": {"mundo": {"acierto": 40, "casos": 30}, "panico": {"acierto": 5, "casos": 90, "baja": True}}}},
           "revision/pesos": {"pesos": {"mundo": {"acierto": 56, "casos": 27}, "panico": {"acierto": 5, "casos": 87, "baja": True}}}})
    pts = rd.armar(a, date(2026, 11, 16), {"CEPU": [1830.0]})
    txt = " ".join(pts)
    assert "CEPU" in txt and "se cumplió" in txt and "GGAL" not in txt  # solo tus papeles
    assert "empezó a fallar" in txt and "panico" not in txt.lower()  # el que ya estaba de baja no se repite
    assert "precio de salida" in txt
    vacio = A({"usuario/cartera": [], "ui/estado": {}})
    assert rd.armar(vacio, date(2026, 11, 16), {}) == [] and rd.avisar(vacio, date(2026, 11, 16), []) is False


PRON, SEN = "pronósticos en vivo", "señales en vivo a 10 ruedas"


def _analistas(antes, ahora):
    a = A({"ui/estado": {"comite": {"pesos": ahora}}, "revision/pesos": {"pesos": antes}})
    return rd.armar(a, date(2026, 12, 28), {})


def test_cambio_de_medida_no_es_una_falla():
    """28/12/2026: los casos reales del Corresponsal y el Anticipador."""
    pts = _analistas({"mundo": {"peso": 1.71, "acierto": 68, "casos": 59, "fuente": PRON}, "anticipador": {"peso": 2.0, "acierto": 100, "casos": 15, "fuente": PRON}},
                     {"mundo": {"peso": 1.02, "acierto": 51, "casos": 682, "fuente": SEN}, "anticipador": {"peso": 0.0, "acierto": 17, "casos": 78, "fuente": SEN, "baja": True}})
    assert len(pts) == 2 and all("cambió la forma de medirlo" in x for x in pts)
    assert not any("empezó a fallar" in x or "bajó de" in x for x in pts)
    assert "51% en 682 casos" in pts[0] and "Su voto pesa menos" in pts[0]
    assert "17% en 78 casos" in pts[1] and "dado de baja" in pts[1]


def test_vuelve_a_votar_por_cambio_de_medida():
    pts = _analistas({"anticipador": {"peso": 0.0, "acierto": 17, "casos": 78, "fuente": SEN, "baja": True}},
                     {"anticipador": {"peso": 1.4, "acierto": 60, "casos": 40, "fuente": PRON}})
    assert len(pts) == 1 and "cambió la forma de medirlo" in pts[0] and "vuelve a votar" in pts[0]


def test_con_la_misma_medida_avisa_igual_que_antes():
    x = lambda ac, **k: {"mundo": {"peso": 1.0, "acierto": ac, "casos": 100, "fuente": SEN, **k}}
    assert "empezó a fallar" in _analistas(x(60), x(45))[0]
    assert "quedó dado de baja" in _analistas(x(40), x(30, baja=True))[0]
    assert "volvió a votar" in _analistas(x(30, baja=True), x(40))[0]
    # cambia la medida pero no pasa nada importante: no escribe
    assert _analistas({"mundo": {"peso": 1.1, "acierto": 53, "casos": 60, "fuente": PRON}}, x(51)) == []
