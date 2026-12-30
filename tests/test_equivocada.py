"""29/12: 'qué mostraría que la idea está equivocada' informa y no cambia nada más de la propuesta."""
import copy

import pytest

from mesa.agentes import equivocada as E

P = {"id": "1", "ticker": "KO", "resumen_jefe": "Ventas subieron 12% y paga dividendos.", "plan": {"entrada": 100, "stop": 92, "objetivo": 115}, "cantidad_sugerida": 10,
     "senales": [{"agente": "fundamentos", "direccion": 1, "fuerza": .5, "texto": "Gana plata hace 10 años."}], "decision": "pendiente"}
EV = [{"tipo": "balance", "ticker": "KO", "fecha": "2027-02-12"}, {"tipo": "balance", "ticker": "KO", "fecha": "2026-10-20"}, {"tipo": "dividendo", "ticker": "KO", "fecha": "2027-01-05"}]


class IA:
    disponible = True

    def __init__(self, r):
        self.r, self.n = r, 0

    def json(self, *a, **k):
        self.n += 1
        if isinstance(self.r, Exception):
            raise self.r
        return self.r


BUENA = {"hecho": "Si las ventas dejan de crecer en el próximo balance.", "dato": "Ventas contra el mismo trimestre del año anterior"}


def test_con_ia_agrega_solo_ese_campo_y_la_fecha_sale_del_calendario():
    antes = copy.deepcopy(P)
    x = E.anotar(P, "cedears", EV, "2026-12-29", IA(BUENA))
    assert P == antes and {k: v for k, v in x.items() if k != "equivocada"} == antes
    assert x["equivocada"]["fuente"] == "ia" and x["equivocada"]["fecha"] == "2027-02-12"
    assert x["equivocada"]["texto"] == ("La idea estaría equivocada si las ventas dejan de crecer en el próximo balance. "
                                        "Qué mirar: Ventas contra el mismo trimestre del año anterior. Próximo balance: 12/2.")


@pytest.mark.parametrize("r", [
    None, [], {}, {"hecho": "", "dato": ""}, {"hecho": "las ventas caen fuerte"},
    {"hecho": "el precio cae debajo del soporte", "dato": "la cotización diaria"},
    {"hecho": "las ventas caen, y ahí vendé", "dato": "ventas del trimestre"},
    {"hecho": "las ventas caen más de 37%", "dato": "ventas del trimestre"},
    {"hecho": "las ventas caen en el balance del 14/2", "dato": "ventas del trimestre"}])
def test_respuesta_que_no_sirve_va_a_la_regla(r):
    assert E.anotar(P, "cedears", EV, "2026-12-29", IA(r))["equivocada"]["fuente"] == "reglas"


def test_un_numero_que_esta_en_los_datos_se_acepta():
    assert E.anotar(P, "cedears", EV, "2026-12-29", IA({"hecho": "las ventas crecen mucho menos de 12%", "dato": "ventas del trimestre"}))["equivocada"]["fuente"] == "ia"


def test_ventas_no_se_confunde_con_una_orden_de_venta():
    assert E.sirve({"hecho": "bajan las ventas y la ganancia", "dato": "ventas por trimestre"}, "") is not None


def test_sin_ia_y_fondos_sin_nada_concreto():
    assert "riesgo país" in E.anotar({**P, "ticker": "GD30"}, "soberanos", [], "2026-12-29")["equivocada"]["texto"]
    assert "equivocada" not in E.anotar({**P, "ticker": "SPY"}, "cedears", [], "2026-12-29")
    assert "Próximo balance" not in E.anotar(P, "cedears", [], "2026-12-29")["equivocada"]["texto"]


def test_si_falla_no_se_pierde_ninguna_propuesta_y_hay_tope_de_consultas():
    ps = [{**P, "id": str(i)} for i in range(8)]
    assert E.anotar_todas(ps, lambda t: "cedears", EV, "2026-12-29", IA(RuntimeError("x")))[:5] == ps[:5]
    ia = IA(BUENA)
    out = E.anotar_todas(ps, lambda t: "cedears", EV, "2026-12-29", ia)
    assert ia.n == E.MAX_IA and [x["id"] for x in out] == [x["id"] for x in ps] and all(x["equivocada"] for x in out)


def test_nadie_mas_lo_usa_para_decidir():
    from pathlib import Path
    raiz = Path(E.__file__).resolve().parents[1]
    usan = {f.name for f in raiz.rglob("*.py") if '"equivocada"' in f.read_text(encoding="utf-8") or "import equivocada" in f.read_text(encoding="utf-8")}
    assert usan == {"equivocada.py", "ronda.py"}


def test_los_grupos_con_regla_existen_en_la_mesa():
    import re
    from pathlib import Path
    ronda = (Path(E.__file__).resolve().parents[1] / "ronda.py").read_text(encoding="utf-8")
    assert all(re.search(rf'"{g}"', ronda) and E.por_reglas("ZZZZ", g) for g in ("acciones", "cedears", "ons", "soberanos"))
