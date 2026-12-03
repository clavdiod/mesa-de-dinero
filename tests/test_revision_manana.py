from datetime import date

from mesa.agentes import revision_manana as rm

HOY = date(2026, 12, 1)


def _estado(**precios):
    return {"precios": {tk: {"ultimo": p, "grupo": "acciones"} for tk, p in precios.items()}, "senales": [],
            "seguimiento_cartera": {}, "proyeccion_cartera": {}}


def _pos(tk, compra, alarma=None, obj=None, vence=None):
    c = {"ticker": tk, "precio": compra, "alertas": [{"tipo": "baja", "nivel": alarma}] if alarma else []}
    if obj:
        c["objetivo_idea"] = obj
    if vence:
        c["vence"] = vence
    return c


def test_mantener_con_alarma_y_objetivo():
    inf = rm.armar([_pos("PAMP", 4290, 4050, 5300, "2027-02-26")], _estado(PAMP=4545), HOY)
    assert inf["atencion"] == 0 and "Nada que hacer" in inf["corto"]
    assert "MANTENER hasta el 26/02/27" in inf["lineas"][0] and "alarma 4.050" in inf["lineas"][0]


def test_vender_solo_por_alarma_y_va_primero():
    inf = rm.armar([_pos("EDN", 1087, 817.5), _pos("YPFD", 11000, 8000)], _estado(EDN=1200, YPFD=7900), HOY)
    assert inf["lineas"][0].startswith("🚨 YPFD") and "VENDER" in inf["lineas"][0]
    assert "MANTENER" in inf["lineas"][1] and inf["urgente"]
    assert "YPFD" in inf["corto"] and "EDN" not in inf["corto"]


def test_llego_al_objetivo_deja_correr():
    inf = rm.armar([_pos("TRAN", 2000, 1900, 2500)], _estado(TRAN=2614), HOY)
    assert "LLEGÓ AL OBJETIVO: dejala correr" in inf["lineas"][0] and "VENDER" not in inf["lineas"][0]


def test_noticia_de_la_empresa_en_contra_pide_revisar():
    est = _estado(GGAL=5000)
    est["senales"] = [{"agente": "hechos_emisor", "ticker": "GGAL", "direccion": -1, "fuerza": 0.6, "texto": "Hecho relevante: multa del BCRA"}]
    inf = rm.armar([_pos("GGAL", 4300, 4000)], est, HOY)
    assert "REVISAR" in inf["lineas"][0] and "multa" in inf["lineas"][0]


def test_noticia_a_favor_se_muestra_sin_cambiar_la_accion():
    est = _estado(GGAL=5000)
    est["senales"] = [{"agente": "noticias", "ticker": "GGAL", "direccion": 1, "fuerza": 0.5, "texto": "Ganancia récord"}]
    inf = rm.armar([_pos("GGAL", 4300, 4000)], est, HOY)
    assert "MANTENER" in inf["lineas"][0] and "🟢 Ganancia récord" in inf["lineas"][0]


def test_on_muestra_cobro_y_vencimiento():
    est = {"precios": {"YMCXO": {"ultimo": 101.0, "grupo": "ons"}}}
    fl = {"YMCXO": {"flujos": [{"fecha": "2026-12-10"}], "vence": "2026-12-10", "tir": 7.2}}
    inf = rm.armar([{"ticker": "YMCXO", "precio": 100}], est, HOY, fl)
    assert "VENCE el 10/12" in inf["lineas"][0] and "plata libre" not in inf["lineas"][0]
    assert inf["atencion"] == 0  # la plata del vencimiento es de Clau: no se cuenta como "para mirar"


def test_vencimiento_propone_parecidos_con_pagos_periodicos():
    est = {"precios": {"TTD26": {"ultimo": 101.0, "grupo": "bonos"}}}
    fl = {"TTD26": {"flujos": [{"fecha": "2026-12-15"}], "vence": "2026-12-15", "moneda": "ARS"}}
    renta = {"pesos": [{"ticker": "PARP", "tir": 40.0, "frecuencia": "semestral", "vence": "2027-06-30"},
                       {"ticker": "XYZ", "tir": 30.0, "frecuencia": "mensual", "vence": "2027-03-01"}],
             "lecaps": [{"ticker": "S29E7", "tir": 35.0, "tipo": "LECAP", "dias": 59, "vence": "2027-01-29"}],
             "ons": [{"ticker": "USDON", "tir": 9.0, "frecuencia": "mensual"}]}
    inf = rm.armar([{"ticker": "TTD26", "precio": 100}], est, HOY, fl, renta=renta)
    l = inf["lineas"][0]
    assert "si querés renovarla en algo parecido: XYZ (paga mensual, 30,0% anual, vence 01/03/27)" in l
    assert "USDON" not in l  # misma moneda



def test_plazo_vencido_pide_revisar():
    inf = rm.armar([_pos("METR", 1668, 1500, None, "2026-12-01")], _estado(METR=1900), HOY)
    assert "REVISAR: hoy vence el plazo" in inf["lineas"][0]


def test_largo_plazo_no_pide_vender_por_la_alarma():
    c = _pos("YPFD", 8137, 6100)
    c["largo_plazo"] = True
    inf = rm.armar([c], _estado(YPFD=5850), HOY)
    assert "VENDER" not in inf["lineas"][0].replace("no vender", "") and "MANTENER (largo plazo" in inf["lineas"][0]
    assert inf["atencion"] == 0 and not inf["urgente"]


def test_lista_para_entrar():
    est = _estado(VIST=30000)
    est["senales"] = [{"agente": "grafico", "ticker": "VIST", "direccion": 1, "fuerza": 0.5, "texto": "x"},
                      {"agente": "fundamentos", "ticker": "VIST", "direccion": 1, "fuerza": 0.5, "texto": "y"}]
    inf = rm.armar([_pos("EDN", 1087, 817.5)], {**est, "precios": {**est["precios"], "EDN": {"ultimo": 1200, "grupo": "acciones"}}}, HOY,
                   lista=[{"ticker": "VIST"}])
    assert inf["lineas"][-2] == "Tu lista para entrar:" and "MIRAR PARA ENTRAR" in inf["lineas"][-1]
    assert inf["atencion"] == 0


def test_alarma_subida_desde_decidir_no_pide_vender_si_esta_arriba_del_plan():
    # 02/12: PAMP cerró 4.467,5 bajo la alarma 4.520 que se subió desde "Decidir" el 01/12; la del plan es 4.050
    c = _pos("PAMP", 4290, 4050, 5300, "2027-02-26")
    c["alertas"].append({"tipo": "baja", "nivel": 4520, "creada": "2026-12-01", "nota": "Stop (lo subiste el 01/12): salir."})
    inf = rm.armar([c], _estado(PAMP=4467.5), date(2026, 12, 2))
    assert "VENDER" not in inf["lineas"][0] and "REVISAR" in inf["lineas"][0]
    assert "4.520" in inf["lineas"][0] and "4.050" in inf["lineas"][0]


def test_alarma_subida_igual_vende_si_tambien_perfora_la_del_plan():
    c = _pos("EDN", 1087, 817.5)
    c["alertas"].append({"tipo": "baja", "nivel": 1152, "nota": "Stop (lo subiste el 01/12): salir."})
    inf = rm.armar([c], _estado(EDN=800), date(2026, 12, 2))
    assert "VENDER" in inf["lineas"][0]


def test_alarma_subida_sin_la_del_plan_cargada_usa_el_piso_de_la_proyeccion():
    c = {"ticker": "METR", "precio": 1668, "alertas": [{"tipo": "baja", "nivel": 1834, "creada": "2026-11-30", "nota": "Stop (lo subiste el 30/11): salir."}]}
    est = _estado(METR=1832)
    est["proyeccion_cartera"] = {"METR": {"piso": 1252.5}}
    inf = rm.armar([c], est, date(2026, 12, 2))
    assert "VENDER" not in inf["lineas"][0] and "1.252,5" in inf["lineas"][0]


def test_alarma_tocada_sin_ok_del_supervisor_dice_revisar_no_vender():
    """03/12 (Clau: "antes de salir, análisis de todos los agentes y ok del supervisor")."""
    from datetime import date
    from mesa.agentes import revision_manana as rm
    c = {"ticker": "DGCU2", "precio": 1205, "alertas": [{"tipo": "baja", "nivel": 1358.3, "dejar_correr": True, "nota": "Stop (lo subiste el 03/12): salir."}]}
    est = {"precios": {"DGCU2": {"ultimo": 1350, "grupo": "acciones"}},
           "seguimiento_cartera": {"DGCU2": {"salida": {"a_favor": ["MACD positivo", "gráfico alcista"], "en_contra": []}}},
           "opinion_cartera": {"DGCU2": {"a_favor": ["Técnico"], "en_contra": []}}}
    linea, nivel, _ = rm._accion(c, est, date(2026, 12, 4), {"debate": {"pesa": "alcista", "alcista": "a", "bajista": "b"}})
    assert nivel == 2 and "REVISAR" in linea and "VENDER" not in linea and "supervisor" in linea
    linea, nivel, _ = rm._accion(c, {"precios": est["precios"]}, date(2026, 12, 4), {})
    assert nivel == 3 and "VENDER" in linea and "supervisor da el ok" in linea
