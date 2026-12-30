"""26/12: en CEDEARs el Técnico y el Historiador solo confirman. 29/12: en acciones argentinas también."""
from mesa.agentes import comite


def _c(grupo, *ags):
    return {"ticker": "X", "grupo": grupo, "senales": [{"agente": a, "direccion": 1, "fuerza": 0.8, "texto": ""} for a in ags]}


def test_quien_puede_proponer():
    for a in ("tecnico", "historiador"):
        assert not comite.puede_proponer(a, "cedears") and not comite.puede_proponer(a, "acciones") and comite.puede_proponer(a, None)
    assert comite.puede_proponer("wallstreet", "cedears") and comite.puede_proponer("ganadores", "cedears")
    assert comite.puede_proponer("anticipador_arg", "acciones") and not comite.puede_proponer("panico", "acciones")


def test_en_cedears_no_alcanza_con_ellos():
    v = comite.votar(_c("cedears", "tecnico", "historiador", "economista"), {})
    assert not v["aprobada"] and "probado con la historia" in v["motivo"] and "Técnico" not in v["motivo"]


def test_en_argentinas_tampoco_alcanza_con_ellos():
    v = comite.votar(_c("acciones", "tecnico", "historiador", "economista"), {})
    assert not v["aprobada"] and "Anticipador ARG" in v["motivo"] and "Técnico" not in v["motivo"]


def test_en_argentinas_confirman_al_anticipador():
    v = comite.votar(_c("acciones", "anticipador_arg", "tecnico"), {"tecnico": {"peso": 1.4}})
    assert v["aprobada"] and next(x for x in v["votos"] if x["agente"] == "tecnico")["peso"] == 1.4


def test_los_demas_grupos_no_cambian():
    assert comite.votar(_c("soberanos", "tecnico", "historiador"), {})["aprobada"]


def test_en_cedears_siguen_confirmando_con_el_mismo_peso():
    v = comite.votar(_c("cedears", "wallstreet", "tecnico"), {"tecnico": {"peso": 1.4}})
    assert v["aprobada"] and next(x for x in v["votos"] if x["agente"] == "tecnico")["peso"] == 1.4
