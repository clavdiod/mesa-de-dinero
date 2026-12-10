"""10/12: sin IA, una noticia de inversión por el RIGI de una empresa listada cuenta como positiva."""
from mesa.agentes import con_ia


class SinIA:
    disponible = False

    def json(self, *a, **k):
        return None


def _n(titulo):
    return {"titulo": titulo, "resumen": "", "link": "x", "fuente": "t"}


def test_rigi_es_positivo():
    out = con_ia._noticias([_n("Pampa presentó un proyecto de US$ 500 millones al RIGI")], SinIA())
    assert [(s.ticker, s.direccion) for s in out] == [("PAMP", 1)]


def test_inversion_nueva_es_positiva():
    out = con_ia._noticias([_n("YPF invertirá US$ 2.000 millones en Vaca Muerta")], SinIA())
    assert ("YPFD", 1) in [(s.ticker, s.direccion) for s in out]


def test_lo_negativo_pesa_primero():
    out = con_ia._noticias([_n("YPF suspende la inversión en la planta de GNL")], SinIA())
    assert [(s.ticker, s.direccion) for s in out] == [("YPFD", -1)]


def test_inversores_no_es_inversion():
    out = con_ia._noticias([_n("Los inversores miran a YPF")], SinIA())
    assert out == []
