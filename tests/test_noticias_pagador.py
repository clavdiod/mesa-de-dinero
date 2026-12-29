"""29/12: noticias de quien tiene que pagar (caso Pecom)."""
import pytest

from mesa.agentes import noticias_pagador as np
from mesa.agentes import renta_fija as rf


@pytest.mark.parametrize("t,m", [
    ("Incendio en una planta de químicos de Chubut: la Justicia ordenó a Pecom remediar el daño", "accidente grave"),
    ("PECOM deberá remediar el daño: la Justicia le ordenó pagar una pericia", "problema con la Justicia"),
    ("Ledesma perdió más de $22.800 millones y disparó sus pérdidas", "perdió plata o ventas"),
    ("Celulosa entró en default y pidió el concurso preventivo", "no pagó o puede no pagar"),
    ("La Municipalidad de Córdoba reperfila vencimientos y busca crédito", "quiere cambiar su deuda"),
    ("La Municipalidad de Córdoba pagó un margen 74% más alto para endeudarse", "le cuesta más caro endeudarse"),
    ("Passerini recaudó $80 mil millones a 15 meses pero el mercado pasó factura", "le cuesta más caro endeudarse"),
    ("FIX rebajó la calificación de Genneia", "le bajaron la nota"),
])
def test_noticia_seria(t, m):
    assert np.motivo(t) == m


@pytest.mark.parametrize("t", [
    "River perdió con Boca y quedó afuera", "PCR colocó un bono de US$ 400 millones", "La empresa evitó el default",
    "Vista explota el yacimiento con nuevos pozos", "Pecom hizo un simulacro de incendio", "Moody's mejoró la nota de Central Puerto",
    "Le vaciaron la cuenta con una estafa y la Justicia condenó a Banco Supervielle y Telecom",
    "Havanna prepara su desembarco en China", "El juez del partido de River",
])
def test_no_es_seria(t):
    assert np.motivo(t) is None


def test_nombre_y_a_quien_se_busca():
    assert np.nombre("HAVANNA S.A. Clase I") == "HAVANNA"
    assert np.nombre("LEDESMA S.A.A.I. Clase XV") == "LEDESMA"
    assert np.a_quien_buscar("PETROQUIMICA COMODORO RIVADAVIA S.A. Clase T")["titulo"][0] == "PCR"
    assert "Municipalidad" in np.a_quien_buscar("MUNIC. CDAD. DE CÓRDOBA Serie I - 2025")["buscar"]
    assert np.a_quien_buscar("TESORO NACIONAL TAMAR Capitalizables") is None and np.a_quien_buscar("CORDOBA Clase V") is None


def _n(t, f="2026-12-17T10:00:00+00:00"):
    return {"titulo": t, "link": "https://x", "fecha": f}


def test_el_titular_tiene_que_nombrar_al_emisor_y_no_se_repite():
    c = np.clasificar([_n("Incendio en Chubut - Infobae"), _n("Incendio en Pecom - Infobae"), _n("Incendio en Pecom - Clarín")], ["Pecom"])
    assert [x["titulo"] for x in c] == ["Incendio en Pecom"]


def _prop():
    return {"ons": [{"ticker": "MCC3D", "descripcion": "PECOM SERVICIOS ENERGIA S.A.U Clase III"}, {"ticker": "HVS1D", "descripcion": "HAVANNA S.A. Clase I"},
                    {"ticker": "NPCED", "descripcion": "CENTRAL PUERTO S.A. Clase E"}], "pesos": [{"ticker": "TMG28", "descripcion": "TESORO NACIONAL TAMAR"}]}


def test_pecom_va_al_final_pero_no_sale():
    def buscar(q):
        if "Pecom" in q:
            return [_n("Incendio en la planta de Pecom"), _n("La Justicia ordenó a Pecom remediar el daño")]
        return [_n("Havanna perdió $ 500 millones")] if "HAVANNA" in q else [_n("Central Puerto inauguró un parque solar")]
    p = np.agregar(_prop(), buscar)
    assert [x["ticker"] for x in p["ons"]] == ["HVS1D", "NPCED", "MCC3D"]
    assert p["ons"][2]["noticias"]["grave"] and not p["ons"][0]["noticias"]["grave"] and len(p["ons"][0]["noticias"]["serias"]) == 1
    assert "noticias" not in p["pesos"][0]


def test_si_falla_la_lectura_se_dice_y_la_lista_queda_igual():
    def roto(q):
        raise RuntimeError("sin red")
    p = np.agregar(_prop(), roto)
    assert [x["ticker"] for x in p["ons"]] == ["MCC3D", "HVS1D", "NPCED"] and not p["ons"][0]["noticias"]["revisado"]
    assert not np.agregar(_prop(), lambda q: [], tope=-1)["ons"][0]["noticias"]["revisado"]


def test_minimos_confirmados():
    m = rf.minimos()
    assert m["PQCT"] == 1 and m["NPCE"] == 1 and m["VSCV"] == 1000


def test_el_juez_ledesma_no_es_la_empresa():
    q = np.a_quien_buscar("LEDESMA S.A.A.I. Clase XV")
    c = np.clasificar([_n("Causa $LIBRA: Hornos reemplazará a Ledesma y definirá si las víctimas pueden volver a ser querellantes"),
                       _n("Un balance complicado: Ledesma registró pérdidas por $23.072 millones")], q["titulo"], q["sin"])
    assert [x["motivo"] for x in c] == ["perdió plata o ventas"]
