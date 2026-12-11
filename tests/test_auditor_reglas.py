"""11/12/2026 (Clau: "poné un auditor que esté controlando al supervisor por alguna regla que se le pase").
El auditor se examina con los errores reales de estas semanas: ninguno puede volver a llegar a Clau, y lo que estaba
bien no se puede frenar."""
from datetime import date

from mesa.agentes import auditor as A
from mesa.agentes import veredicto_alarma as va

HOY = date(2026, 12, 11)


def _prop(tk, entrada=5680.0, linea="posicion", **kw):
    p = {"id": "x" + tk, "ticker": tk, "linea": linea, "meses": 3, "fecha": HOY.isoformat(), "hora": "11:20",
         "decision": "pendiente", "precio_al_proponer": entrada, "cantidad_sugerida": 10,
         "plan": {"entrada": entrada, "stop": entrada * 0.75, "objetivo": entrada * 1.25, "vence": "2027-03-11"},
         "resumen_jefe": "Pánico de Kostolany."}
    p.update(kw)
    return p


def _pasa(nuevas, **kw):
    A._PENDIENTES.clear()
    pasan, hs = A.auditar_propuestas(nuevas, HOY, **kw)
    return [p["ticker"] for p in pasan], hs


# ---------------------------------------------------------------- propuestas
def test_ypfd_con_ficha_cara_y_debate_evitar_no_sale():
    deb = {"YPFD": {"fecha": HOY.isoformat(), "supervisor": {"veredicto": "evitar", "titulo": "Evitar: la mayoría en contra"}}}
    tks, hs = _pasa([_prop("YPFD", ficha_frio={"veredicto": "cara", "entrada_cara": ["no paga el riesgo"]})], debates=deb)
    assert tks == []
    assert {h["regla"] for h in hs} >= {"ficha_cara", "debate_evitar"}


def test_debate_de_ayer_no_frena():
    deb = {"SLV": {"fecha": "2026-12-10", "supervisor": {"veredicto": "evitar"}}}
    tks, _ = _pasa([_prop("SLV")], debates=deb)
    assert tks == ["SLV"]


def test_tercer_papel_de_chips_es_la_misma_apuesta():
    cartera = [{"ticker": "TSM"}, {"ticker": "NBIS"}]
    tks, hs = _pasa([_prop("NVDA")], cartera=cartera)
    assert tks == [] and hs[0]["regla"] == "tema"
    # también dentro de la misma ronda: la segunda propuesta ve a la primera
    tks, _ = _pasa([_prop("MRVL"), _prop("AMD")], cartera=[{"ticker": "TSM"}])
    assert tks == ["MRVL"]


def test_bbar_con_riesgo_pais_arriba_del_tope():
    tks, hs = _pasa([_prop("BBAR", sector="bancos")], riesgo_pais=1067, tope_rp=670)
    assert tks == [] and hs[0]["regla"] == "riesgo_pais"
    tks, _ = _pasa([_prop("BBAR", sector="bancos")], riesgo_pais=600, tope_rp=670)
    assert tks == ["BBAR"]


def test_noticia_de_la_empresa_en_contra_frena_pero_la_del_pais_no():
    sen = [{"agente": "hechos_emisor", "ticker": "COME", "direccion": -1, "fuerza": 0.6, "texto": "Default de una ON"}]
    assert _pasa([_prop("COME")], senales=sen)[0] == []
    pais = [{"agente": "mundo", "ticker": "COME", "direccion": -1, "fuerza": 0.6, "texto": "Sacudón en EE.UU.",
             "datos": {"temas": ["eeuu_tasas"]}}]
    assert _pasa([_prop("COME")], senales=pais)[0] == ["COME"]


def test_plan_de_3_meses_que_vence_en_20_ruedas():
    p = _prop("EDN")
    p["plan"]["vence"] = "2027-01-08"
    tks, hs = _pasa([p])
    assert tks == [] and hs[0]["regla"] == "plan"


def test_plan_que_no_cierra_o_precio_en_otra_escala():
    p = _prop("TGSU2")
    p["plan"]["stop"] = p["plan"]["entrada"] * 1.1
    assert _pasa([p])[0] == []
    assert _pasa([_prop("SNDK", precio_al_proponer=5680 * 10)])[0] == []


def test_propuesta_limpia_pasa_sin_notas_y_la_que_ya_tenes_pasa_marcada():
    tks, hs = _pasa([_prop("VIST")])
    assert tks == ["VIST"] and hs == []
    A._PENDIENTES.clear()
    pasan, hs = A.auditar_propuestas([_prop("VIST")], HOY, cartera=[{"ticker": "VIST"}])
    assert [p["ticker"] for p in pasan] == ["VIST"] and not hs[0]["grave"]
    assert "🕵️ Auditor" in pasan[0]["resumen_jefe"]


# ---------------------------------------------------------------- salir / vender
def _salir(**kw):
    v = {"ticker": "X", "veredicto": "salir", "ok": True, "linea": "X 100: SALIR (✅ ok del supervisor). Los analistas…",
         "texto": "X", "motivos_salir": ["más agentes en contra", "el análisis de salida ve más riesgo"], "motivos_seguir": []}
    v.update(kw)
    return v


def test_largo_plazo_nunca_sale():
    v = A.auditar_salida("YPFD", {"ticker": "YPFD", "precio": 8135, "largo_plazo": True}, 5600, _salir(), HOY)
    assert v["veredicto"] == "atento" and v["auditor"]["frena"] and "ATENTO" in v["linea"]


def test_hasta_recuperar_no_sale():
    v = A.auditar_salida("BBAR", {"ticker": "BBAR", "precio": 5696.59, "cantidad": 22, "hasta_recuperar": True}, 4800, _salir(), HOY)
    assert v["veredicto"] == "atento"


def test_datos_que_no_cierran_sndk_y_ttd26():
    v = A.auditar_salida("SNDK", {"ticker": "SNDK", "precio": 4000}, 400, _salir(), HOY)
    assert v["veredicto"] == "atento" and "split" in v["texto"]
    v = A.auditar_salida("TTD26", {"ticker": "TTD26", "precio": 1.51}, 152, _salir(), HOY)
    assert v["veredicto"] == "atento"


def test_motivo_repetido_y_salir_sin_motivos():
    v = A.auditar_salida("METR", {"ticker": "METR", "precio": 1668}, 1600,
                         _salir(motivos_salir=["más agentes en contra", "más agentes en contra"]), HOY)
    assert v["veredicto"] == "atento"
    v = A.auditar_salida("METR", {"ticker": "METR", "precio": 1668}, 1600, _salir(motivos_salir=[]), HOY)
    assert v["veredicto"] == "atento"


def test_noticia_del_pais_como_unico_motivo():
    v = {**_salir(motivos_salir=["noticia de la empresa en contra"]), "_noticias": ["🔴 Empresa: sube el riesgo país tras el sacudón"]}
    assert A.auditar_salida("GGAL", {"ticker": "GGAL", "precio": 6000}, 5800, v, HOY)["veredicto"] == "atento"


def test_salir_al_vencer_con_plazo_lejos_o_con_suba():
    jz = {"juicio": "salir_al_vencer", "frase": "-"}
    v = A.auditar_salida("PAMP", {"ticker": "PAMP", "precio": 4290, "vence": "2027-02-24"}, 4300,
                         {"veredicto": "mantener", "motivos_salir": [], "motivos_seguir": [], "juicio": jz, "texto": ""}, HOY)
    assert v["auditor"]["frena"] and v["juicio"]["juicio"] != "salir_al_vencer"
    v = A.auditar_salida("PAMP", {"ticker": "PAMP", "precio": 4290, "vence": "2026-12-11"}, 4300,
                         {"veredicto": "mantener", "motivos_salir": [], "motivos_seguir": [], "juicio": jz, "texto": "",
                          "_potencial": 18}, HOY)
    assert v["juicio"]["juicio"] == "estirar"


def test_un_salir_bien_armado_no_se_frena():
    v = A.auditar_salida("DGCU2", {"ticker": "DGCU2", "precio": 1205}, 1100, _salir(), HOY)
    assert v["veredicto"] == "salir" and v["ok"] and "auditor" not in v


def test_diario_pasa_por_el_auditor():
    # tres agentes en contra (salir con ok), pero el precio de compra está en otra escala: el auditor lo frena
    est = {"opinion_cartera": {"SNDK": {"a_favor": [], "en_contra": ["Técnico", "Volumen", "Fuerza relativa"]}},
           "seguimiento_cartera": {"SNDK": {"salida": {"a_favor": [], "en_contra": ["MACD", "gráfico"]}}}}
    ok = va.diario("SNDK", {"ticker": "SNDK", "precio": 420}, 400, est, {}, None)
    assert ok["veredicto"] == "salir"
    mal = va.diario("SNDK", {"ticker": "SNDK", "precio": 4200}, 400, est, {}, None)
    assert mal["veredicto"] == "atento" and (mal.get("auditor") or {}).get("frena")


def test_quiere_salir_respeta_al_auditor():
    from mesa.ronda import _quiere_salir
    assert _quiere_salir({"veredicto": "salir"})
    assert not _quiere_salir({"veredicto": "salir", "auditor": {"frena": True}})


# ---------------------------------------------------------------- registro y viernes
class _Alm(dict):
    def put(self, k, v):
        self[k] = v


def test_volcar_no_repite_y_el_viernes_lo_cuenta():
    a = _Alm()
    A._PENDIENTES.clear()
    _pasa([_prop("NVDA")], cartera=[{"ticker": "TSM"}, {"ticker": "NBIS"}])
    A.volcar(a, "11:20")
    _pasa([_prop("NVDA")], cartera=[{"ticker": "TSM"}, {"ticker": "NBIS"}])
    A.volcar(a, "11:30")
    assert len(a[A.CLAVE]) == 1
    ui = A.resumen_ui(a, HOY)
    assert ui["semana"] == {"total": 1, "frenos": 1} and ui["hoy"][0]["ticker"] == "NVDA"
    lin = A.lineas_informe(a[A.CLAVE], HOY)
    assert "1 frenados" in lin[0] and "línea de posiciones" in lin[1]
    assert "no tuvo que frenar" in A.lineas_informe([], HOY)[0]
