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


def test_mantener_con_objetivo_sin_hablar_de_la_alarma():
    """03/12 (Clau: "no me interesan mis alarmas"): la línea no se arma con la alarma."""
    inf = rm.armar([_pos("PAMP", 4290, 4050, 5300, "2027-02-26")], _estado(PAMP=4545), HOY)
    assert inf["atencion"] == 0 and "Nada que hacer" in inf["corto"]
    assert "MANTENER hasta el 26/02/27" in inf["lineas"][0] and "alarma" not in inf["lineas"][0]


def test_la_alarma_sola_no_pide_vender():
    inf = rm.armar([_pos("EDN", 1087, 817.5), _pos("YPFD", 11000, 8000)], _estado(EDN=1200, YPFD=7900), HOY)
    assert not any("VENDER" in l for l in inf["lineas"]) and not inf["urgente"]


def test_vender_cuando_analistas_y_noticias_lo_confirman_y_va_primero():
    est = _estado(EDN=1200, YPFD=7900)
    est["senales"] = [{"agente": "hechos_emisor", "ticker": "YPFD", "direccion": -1, "fuerza": 0.7, "texto": "Hecho relevante: pierde la concesión"}]
    est["opinion_cartera"] = {"YPFD": {"a_favor": [], "en_contra": ["Técnico", "Volumen"]}}
    inf = rm.armar([_pos("EDN", 1087), _pos("YPFD", 11000)], est, HOY, extras={"YPFD": {"debate": {"pesa": "bajista", "alcista": "a", "bajista": "b"}}})
    assert inf["lineas"][0].startswith("🚨 YPFD") and "VENDER (✅ ok del supervisor)" in inf["lineas"][0] and "concesión" in inf["lineas"][0]
    assert inf["urgente"] and "EDN" not in inf["corto"]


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


def test_dgcu2_alarma_tocada_con_analistas_a_favor_mantener():
    """03/12: DGCU2 tocó 1.358,30; los analistas la ven para seguir: MANTENER, la alarma no cuenta."""
    from datetime import date
    c = {"ticker": "DGCU2", "precio": 1205, "alertas": [{"tipo": "baja", "nivel": 1358.3, "dejar_correr": True, "nota": "Stop (lo subiste el 03/12): salir."}]}
    est = {"precios": {"DGCU2": {"ultimo": 1350, "grupo": "acciones"}},
           "seguimiento_cartera": {"DGCU2": {"salida": {"a_favor": ["MACD positivo", "gráfico alcista"], "en_contra": []}}},
           "opinion_cartera": {"DGCU2": {"a_favor": ["Técnico"], "en_contra": []}}}
    linea, nivel, _ = rm._accion(c, est, date(2026, 12, 4), {"debate": {"pesa": "alcista", "alcista": "a", "bajista": "b"}})
    assert nivel == 0 and "MANTENER" in linea and "VENDER" not in linea
    linea, nivel, _ = rm._accion(c, {"precios": est["precios"]}, date(2026, 12, 4), {})
    assert nivel == 0 and "VENDER" not in linea  # sin nadie en contra, tampoco


def test_sacudon_del_pais_no_es_noticia_de_la_empresa():
    """11/12: YPFD y GGAL decían "REVISAR: noticia de la empresa en contra" por el sacudón de EE.UU. del Corresponsal."""
    est = _estado(GGAL=4887.5)
    est["senales"] = [{"agente": "mundo", "ticker": "GGAL", "direccion": -1, "fuerza": 0.5,
                       "texto": "EE.UU.: sacudón (38 titulares)", "datos": {"tema": "pais_us_neg"}}]
    l = rm.armar([_pos("GGAL", 4460)], est, HOY)["lineas"][0]
    assert "noticia de la empresa" not in l and "MANTENER" in l and "🌎 Contexto" in l and "sacudón" in l


def test_noticia_de_la_empresa_del_corresponsal_sigue_contando():
    est = _estado(NVDA=9210)
    est["senales"] = [{"agente": "mundo", "ticker": "NVDA", "direccion": -1, "fuerza": 0.5,
                       "texto": "Noticia de la empresa: «Nvidia sinks 5%»", "datos": {"tema": "empresa_hecho"}}]
    l = rm.armar([_pos("NVDA", 10780)], est, HOY)["lineas"][0]
    assert "REVISAR: noticia de la empresa en contra" in l


def test_lo_que_ya_tenes_no_sigue_en_la_lista():
    inf = rm.armar([_pos("VIST", 30380)], _estado(VIST=29640, IRSA=2015), HOY, lista=[{"ticker": "VIST"}, {"ticker": "IRSA"}])
    assert not any(l.startswith("🔭 VIST") for l in inf["lineas"]) and any(l.startswith("🔭 IRSA") for l in inf["lineas"])
    assert [p["ticker"] for p in inf["papeles"] if p["de"] == "lista"] == ["IRSA"]
