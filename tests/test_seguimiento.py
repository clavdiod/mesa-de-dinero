from datetime import date

from mesa.agentes import seguimiento
from mesa.nucleo.contexto import Contexto
from mesa.nucleo.modelos import Senal


def _p(estado="abierta"):
    return {"ticker": "TXAR", "decision": "aprobada",
            "plan": {"entrada": 700.0, "stop": 670.0, "objetivo": 790.0},
            "seguimiento": {"estado": estado, "precio_entrada": 700.0}}


def _ctx(ult, eventos=()):
    return Contexto(date(2026, 10, 21), "12:00", {"acciones": [{"simbolo": "TXAR", "ultimo": ult}]}, eventos=list(eventos))


def test_sube_stop_a_cero_al_ganar_1r():
    c = seguimiento.consejo(_p(), _ctx(731), [], 0.0)
    assert c["accion"] == "subir_stop" and c["stop_sugerido"] == 700.0


def test_sale_si_la_idea_se_rompe():
    contra = [Senal("macro_dolar", "TXAR", -1, 0.8, "Riesgo país se dispara")]
    c = seguimiento.consejo(_p(), _ctx(705), contra, -0.8)
    assert c["accion"] == "salir" and "Riesgo país" in c["texto"]


def test_avisa_antes_del_balance():
    ev = [{"tipo": "balance", "ticker": "TXAR", "fecha": "2026-10-23"}]
    assert seguimiento.consejo(_p(), _ctx(705, ev), [], 0.0)["accion"] == "antes_balance"


def test_ganando_15_o_mas_el_balance_solo_informa():
    ev = [{"tipo": "balance", "ticker": "TXAR", "fecha": "2026-10-23"}]
    assert seguimiento.consejo(_p(), _ctx(804, ev), [], 0.0)["accion"] == "antes_balance"  # +14,9%
    c = seguimiento.consejo(_p(), _ctx(805, ev), [], 0.0)  # +15%
    assert c["accion"] == "subir_stop" and "balance el 23/10" in c["texto"] and "conviene salir" not in c["texto"] and c["balance"] == "2026-10-23"
    assert "balance" not in seguimiento.consejo(_p(), _ctx(805), [], 0.0)["texto"]
    roto = seguimiento.consejo(_p(), _ctx(805, ev), [Senal("macro_dolar", "TXAR", -1, 0.8, "Malo")], -0.8)
    assert roto["accion"] == "salir"  # si la idea se rompe, se sigue saliendo


def test_el_balance_que_aparece_despues_actualiza_el_texto():
    p = _p(); reg = type("R", (), {"abiertas": lambda self: [p]})()
    seguimiento.revisar(reg, _ctx(805), {}, lambda s: 0.0)
    ev = [{"tipo": "balance", "ticker": "TXAR", "fecha": "2026-10-23"}]
    assert seguimiento.revisar(reg, _ctx(805, ev), {}, lambda s: 0.0) == []  # sin otro aviso al celular
    assert "balance el 23/10" in p["seguimiento"]["consejo"]["texto"]


def test_cancela_orden_pendiente_si_la_mesa_ya_no_la_ve():
    assert seguimiento.consejo(_p("pendiente"), _ctx(720), [], -0.4)["accion"] == "cancelar"


def _pos():
    return {"ticker": "TXAR", "decision": "aprobada", "linea": "posicion", "tipo_posicion": "panico",
            "plan": {"entrada": 700.0, "stop": 525.0, "objetivo": 840.0},
            "seguimiento": {"estado": "abierta", "precio_entrada": 700.0}}


def test_posicion_de_panico_no_sale_por_estar_entre_las_mas_debiles():
    # 02/12 NBIS: compra de pánico de Kostolany; la caída previa (fuerza relativa en contra) es la tesis
    contra = [Senal("fuerza_relativa", "TXAR", -1, 0.9, "-38.1% en 20 ruedas: de los más débiles"),
              Senal("wallstreet", "TXAR", -1, 0.5, "cuchillo que cae")]
    c = seguimiento.consejo(_pos(), _ctx(690), contra, -0.9)
    assert c["accion"] == "mantener"


def test_posicion_sale_con_hecho_relevante():
    veto = [Senal("hechos", "TXAR", -1, 0.9, "Concurso preventivo", veto=True)]
    c = seguimiento.consejo(_pos(), _ctx(690), veto, -0.9)
    assert c["accion"] == "salir" and "Concurso" in c["texto"]
