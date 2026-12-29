"""29/12/2026 (Clau): el Cazador aclara que lo que promete es sin comisión y no está probado hacia adelante. Voto, fuerza y plazo no cambian."""
from mesa.agentes import ganadores as G


def _s(exc=3.5, activa=True):
    prueba = {"estrategias": {"gap": {"activa": activa, "plazo": 60, "horizontes": {"60": {"exceso": exc}}}}}
    x = {"ticker": "KO", "estrategias": {"gap": "abrió 5% arriba con volumen 3.0 veces el normal y cerró firme"}}
    return G.senales([x], prueba, lambda tk: True)


def test_el_mensaje_aclara_y_entra_en_la_libreta():
    s, = _s()
    assert s.texto.endswith(G.HACIA_ADELANTE) and "+3.5% al promedio a 60 ruedas" in s.texto
    assert "sin comisión; hacia adelante rindió cerca de la mitad" in s.texto[:240]


def test_voto_fuerza_y_plazo_no_cambian():
    s, = _s()
    assert (s.agente, s.direccion, s.fuerza, s.datos) == ("ganadores", 1, 0.62, {"estrategias": ["gap"], "plazo": 60})
    assert _s(activa=False) == []
