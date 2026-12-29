"""Casos reales que fallaron (28/10 al 03/11). Si alguno vuelve a fallar, la mesa no se publica."""
import math
from datetime import date, timedelta

from mesa.agentes import proyeccion as P, seguimiento_cartera as S


def _velas(desde: date, n: int, precio: float, paso: float = 0.0):
    out, d, p = [], desde, precio
    while len(out) < n:
        if d.weekday() < 5:
            p *= 1 + paso + 0.004 * math.sin(len(out) / 3)
            out.append({"fecha": d.isoformat(), "cierre": p, "maximo": p * 1.01, "minimo": p * 0.99, "apertura": p})
        d += timedelta(days=1)
    return out


def _correr(pos, precio, velas, hoy, hora, maximo=None, opinion=None, noticias=None, extra_titulo=None):
    t = {"ultimo": precio, "grupo": "acciones", "variacion": 0.5, "maximo": maximo or precio,
         "fecha": f"{hoy.isoformat()}T{hora}:00", "cierre_anterior": precio, "volumen": 10000, **(extra_titulo or {})}
    tit = lambda tk: t
    pr = P.para_cartera([pos], tit, lambda tk: velas, opinion or {}, [], {}, {}, None, [], hora=hora)
    out, av = S.armar([pos], pr, opinion or {}, [], [], {}, {}, hoy, hora, [], noticias or {})
    av, fuera = S.auditar(av, tit, hoy, hora, {})
    return out[pos["ticker"]], av, fuera


def test_tran_dia_de_compra_no_dice_vender():
    """28/10: TRAN tocó 2.300 a la mañana ANTES de la compra (2.158): no hay ganancia 'devuelta' el mismo día."""
    hoy = date(2026, 10, 28)
    v = _velas(date(2025, 11, 1), 250, 2000, 0.0005)
    g, av, _ = _correr({"ticker": "TRAN", "cantidad": 84, "precio": 2158, "fecha": hoy.isoformat()}, 2168, v, hoy, "15:10", maximo=2300)
    assert g["sugerida"] not in ("vender_todo", "vender_mitad") and not av


def test_antes_de_las_11_no_hay_alarmas():
    """03/11 10:30: IBB figuraba a 12.400 (precio viejo) y mandó 'VENDÉ TODO'."""
    hoy = date(2026, 11, 3)
    v = _velas(date(2025, 11, 1), 250, 11000, 0.0006)
    g, av, fuera = _correr({"ticker": "IBB", "cantidad": 10, "precio": 12700, "fecha": "2026-10-22"}, 12400, v, hoy, "10:30", maximo=13650)
    assert not av


def test_rozar_el_nivel_por_poco_no_dispara():
    """03/11 10:35: IBB tocó por $5 el nivel de 'asegurar la mitad' y rebotó."""
    hoy = date(2026, 11, 3)
    v = _velas(date(2025, 11, 1), 250, 11000, 0.0006)
    v[-3]["maximo"] = 13650
    g, av, _ = _correr({"ticker": "IBB", "cantidad": 10, "precio": 12700, "fecha": "2026-10-22"}, 13170, v, hoy, "11:10", maximo=13300)
    assert g["sugerida"] not in ("vender_todo", "vender_mitad")


def test_plan_largo_no_se_acorta_por_tema_general():
    """30/10: YPFD (plan de 20 ruedas) pasó a 'salir mañana' por un titular de la Fed."""
    hoy = date(2026, 10, 30)
    v = _velas(date(2025, 11, 1), 250, 7000, 0.0003)
    pos = {"ticker": "YPFD", "cantidad": 36, "precio": 8135, "fecha": "2026-10-29", "vence": "2026-11-26",
           "alertas": [{"tipo": "baja", "nivel": 7470, "moneda": "ARS", "nota": "stop del plan"}]}
    nots = {"YPFD": [{"dir": -1, "fuerza": 0.8, "texto": "La Reserva Federal sube tasas o se endurece", "agente": "mundo"}]}
    op = {"YPFD": {"veredicto": "en contra", "a_favor": [], "en_contra": ["Técnico", "Economista", "Corresponsal"]}}
    g, av, _ = _correr(pos, 7800, v, hoy, "15:00", opinion=op, noticias=nots)
    assert g["vence"] >= "2026-11-20"


def test_precio_viejo_se_descarta():
    hoy = date(2026, 11, 3)
    av = [{"ticker": "IBB (VENDER)", "texto": "🚨 IBB: VENDÉ"}]
    ok, fuera = S.auditar(av, lambda tk: {"fecha": "2026-11-02T16:59:00", "ultimo": 12400}, hoy, "11:30", {})
    assert not ok and "viejo" in fuera[0]


def test_decision_de_mantener_se_respeta():
    hoy = date(2026, 11, 3)
    av = [{"ticker": "TRAN (VENDER)", "texto": "🚨 TRAN: VENDÉ TODO"}]
    ok, fuera = S.auditar(av, lambda tk: {"fecha": f"{hoy.isoformat()}T11:20:00", "ultimo": 2180}, hoy, "11:25",
                          {"TRAN": {"fecha": hoy.isoformat(), "accion": "mantener"}})
    assert not ok


def test_devolver_ganancia_lo_deciden_los_agentes():
    """26/11: PAMP llegó a +7,2% (4.600) y volvió a +3,1%: la mesa mandó 'VENDÉ LA MITAD'. Clau: que decidan los analistas."""
    hoy = date(2026, 11, 26)
    v = _velas(date(2025, 11, 1), 250, 4000, 0.0003)
    pos = {"ticker": "PAMP", "cantidad": 20, "precio": 4290, "fecha": "2026-11-24"}
    t = {"ultimo": 4423, "grupo": "acciones", "variacion": -1.0, "maximo": 4600, "fecha": f"{hoy.isoformat()}T11:00:00",
         "cierre_anterior": 4440, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, [], {}, {}, None, [], hora="11:00")
    pr["PAMP"]["max_desde_compra"] = 4600
    sigue = lambda *a: {"accion": "dejar_correr", "puntaje": 2, "a_favor": ["MACD positivo", "el gráfico es alcista"], "en_contra": []}
    cae = lambda *a: {"accion": "vender_todo", "puntaje": -2, "a_favor": [], "en_contra": ["el gráfico sigue cayendo", "MACD negativo"]}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "11:00", [], {}, analizar_salida=sigue)
    assert out["PAMP"]["sugerida"] == "mantener" and not av
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "11:00", [], {}, analizar_salida=cae)
    assert out["PAMP"]["sugerida"] == "vender_todo" and "más motivos para que siga bajando" in av[0]["texto"]


def test_posicion_larga_no_vende_por_devolver_un_dia():
    """27/11: EDN (posición a 3 meses, comprada el 26/11 a 1.087) llegó a 1.152 y volvió a +1,4%: 'VENDÉ TODO AHORA'."""
    hoy = date(2026, 11, 27)
    v = _velas(date(2025, 11, 1), 250, 1000, 0.0003)
    pos = {"ticker": "EDN", "cantidad": 55, "precio": 1087, "fecha": "2026-11-26", "propuesta_id": "ee0",
           "alertas": [{"tipo": "baja", "nivel": 817.5, "moneda": "ARS", "nota": "Alarma de venta, stop del plan"}]}
    props = [{"id": "ee0", "ticker": "EDN", "linea": "posicion", "meses": 3, "decision": "pendiente",
              "plan": {"entrada": 1090, "stop": 817.5, "objetivo": 1362.5, "vence": "2027-02-24"}}]
    t = {"ultimo": 1102, "grupo": "acciones", "variacion": -1.0, "maximo": 1152, "fecha": f"{hoy.isoformat()}T14:10:00",
         "cierre_anterior": 1110, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, props, {}, {}, None, [], hora="14:10")
    pr["EDN"]["max_desde_compra"] = 1152
    out, av = S.armar([pos], pr, {}, props, [], {}, {}, hoy, "14:10", [], {})
    assert out["EDN"]["sugerida"] not in ("vender_todo", "vender_mitad") and not av


def test_posicion_larga_no_vende_la_mitad_porque_la_mesa_este_en_contra():
    """27/11 15:50: METR (posición a 3 meses, compra 1.668, hoy 1.865): 'VENDÉ LA MITAD: la mesa hoy está en contra'."""
    hoy = date(2026, 11, 27)
    v = _velas(date(2025, 11, 1), 250, 1700, 0.0003)
    pos = {"ticker": "METR", "cantidad": 44, "precio": 1668, "fecha": "2026-11-25", "propuesta_id": "513", "objetivo_idea": 2087.5,
           "alertas": [{"tipo": "baja", "nivel": 1252.5, "moneda": "ARS", "nota": "Alarma de venta, stop del plan"}]}
    props = [{"id": "513", "ticker": "METR", "linea": "posicion", "meses": 3, "decision": "pendiente",
              "plan": {"entrada": 1670, "stop": 1252.5, "objetivo": 2087.5, "vence": "2027-02-23"}}]
    t = {"ultimo": 1865, "grupo": "acciones", "variacion": 1.0, "maximo": 1880, "fecha": f"{hoy.isoformat()}T15:50:00",
         "cierre_anterior": 1846, "volumen": 10000}
    op = {"METR": {"veredicto": "en contra", "a_favor": [], "en_contra": ["Técnico", "Economista"]}}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, op, props, {}, {}, None, [], hora="15:50")
    assert pr["METR"]["consejo"] == "Tomar parte"
    nots = {"METR": [{"dir": -1, "fuerza": 0.5, "texto": "Titular en contra", "agente": "noticias"}]}
    out, av = S.armar([pos], pr, op, props, [], {}, {}, hoy, "15:50", [], nots)
    assert out["METR"]["sugerida"] not in ("vender_todo", "vender_mitad") and not any("VEND" in a["ticker"] for a in av)


def test_posicion_larga_el_balance_no_corta_el_plazo():
    """27/11: en una posición a 3 meses el balance del trimestre no puede terminar en 'se cumplió el plazo: vendé'."""
    from mesa.agentes.seguimiento_cartera import replantear_plazo
    hoy = date(2026, 11, 27)
    ev = [{"tipo": "balance", "ticker": "EDN", "fecha": "2026-12-03"}]
    v, mot = replantear_plazo("EDN", "2027-02-24", date(2026, 11, 26), hoy, {}, {}, ev, [])
    assert v == "2027-02-24" and not mot
    v, mot = replantear_plazo("EDN", "2026-12-15", date(2026, 11, 26), hoy, {}, {}, ev, [])  # idea corta: sí lo corta
    assert v < "2026-12-03" and "balance" in mot[0]
    v, _ = replantear_plazo("EDN", "2026-12-15", date(2026, 11, 26), hoy, {"resultado_pct": 14.9}, {}, ev, [])
    assert v < "2026-12-03"
    v, mot = replantear_plazo("EDN", "2026-12-15", date(2026, 11, 26), hoy, {"resultado_pct": 15.0}, {}, ev, [])  # 29/12: ganando 15% no lo corta
    assert v == "2026-12-15" and "solo informa" in mot[0]


def test_plan_dejar_correr_no_vende_la_mitad_si_los_agentes_estan_divididos():
    """30/11 13:00: TRAN (compra 2.050, plan 'dejar correr' con alarma al 10% del máximo) a 2.650: 'VENDÉ LA MITAD, los agentes están divididos'."""
    hoy = date(2026, 11, 30)
    v = _velas(date(2025, 11, 1), 250, 2000, 0.0005)
    pos = {"ticker": "TRAN", "cantidad": 22, "precio": 2050, "fecha": "2026-11-20", "objetivo_idea": 2462.0,
           "objetivo_usuario": 2300.0, "alarma_escalon": 2075.0, "trailing_pct": 10.0,
           "alertas": [{"tipo": "baja", "nivel": 1799.0, "moneda": "ARS", "nota": "Alarma de venta"}]}
    t = {"ultimo": 2650, "grupo": "acciones", "variacion": 7.5, "maximo": 2670, "fecha": f"{hoy.isoformat()}T13:00:00",
         "cierre_anterior": 2466, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, [], {}, {}, None, [], hora="13:00")
    pr["TRAN"]["max_desde_compra"] = 2670
    divididos = lambda *a: {"accion": "vender_mitad", "puntaje": 0, "texto": "VENDÉ LA MITAD", "alarma": 2580.0, "objetivo": 2860.0,
                            "a_favor": ["MACD positivo"], "en_contra": ["el próximo techo está a menos de 3%"]}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "13:00", [], {}, analizar_salida=divididos)
    g = out["TRAN"]
    assert g["sugerida"] not in ("vender_todo", "vender_mitad") and not any("VEND" in a["ticker"] for a in av)
    assert "no hace falta vender" in g["por_que"]
    cae = lambda *a: {"accion": "vender_todo", "puntaje": -2, "texto": "VENDÉ", "alarma": 2580.0, "objetivo": 2860.0,
                      "a_favor": [], "en_contra": ["el gráfico sigue cayendo", "MACD negativo"]}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "13:00", [], {}, analizar_salida=cae)
    assert out["TRAN"]["sugerida"] == "vender_todo"


def test_precio_de_salida_sin_trailing_no_vende_la_mitad_si_los_agentes_estan_divididos():
    """30/11 15:50: CEPU (quedan 10 a 1.791, 'esperar y vender con ganancia', salida 1.850) a 1.915: 'VENDÉ LA MITAD, agentes divididos'."""
    hoy = date(2026, 11, 30)
    v = _velas(date(2025, 11, 1), 250, 1800, 0.0002)
    pos = {"ticker": "CEPU", "cantidad": 10, "precio": 1791, "fecha": "2026-10-30", "vence": "2027-11-12", "objetivo_usuario": 1850,
           "alertas": [{"tipo": "baja", "nivel": 1345.0, "moneda": "ARS", "nota": "Alarma de revisión"}]}
    t = {"ultimo": 1915, "grupo": "acciones", "variacion": 2.0, "maximo": 1940, "fecha": f"{hoy.isoformat()}T15:50:00",
         "cierre_anterior": 1876, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, [], {}, {}, None, [], hora="15:50")
    divididos = lambda *a: {"accion": "vender_mitad", "puntaje": 0, "texto": "VENDÉ LA MITAD", "alarma": 1857.55, "objetivo": 2068.2,
                            "a_favor": ["MACD positivo"], "en_contra": ["la mesa está en contra (2 contra 1)"]}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "15:50", [], {}, analizar_salida=divididos)
    g = out["CEPU"]
    assert g["sugerida"] not in ("vender_todo", "vender_mitad") and not any("VEND" in a["ticker"] for a in av)
    assert "1.858" in g["por_que"]


def test_fin_de_plazo_con_suba_estira_el_plazo():
    """01/12: PAMP (compra 4.290 el 25/11, plazo hasta el 02/12) en 4.545: 'SALIR MAÑANA · vence el plazo' con proyección de suba."""
    hoy = date(2026, 12, 1)
    v = _velas(date(2025, 11, 1), 250, 4200, 0.0003)
    pos = {"ticker": "PAMP", "cantidad": 20, "precio": 4290, "fecha": "2026-11-25", "vence": "2026-12-02",
           "alertas": [{"tipo": "baja", "nivel": 3950.0, "moneda": "ARS", "nota": "Alarma de venta"}]}
    t = {"ultimo": 4545, "grupo": "acciones", "variacion": 1.0, "maximo": 4592, "fecha": f"{hoy.isoformat()}T13:00:00",
         "cierre_anterior": 4500, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, [], {}, {}, None, [], hora="13:00")
    sube = lambda *a: {"accion": "dejar_correr", "puntaje": 2, "texto": "", "alarma": 4400.0, "objetivo": 5000.0,
                       "a_favor": ["MACD positivo", "el gráfico es alcista"], "en_contra": []}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, hoy, "13:00", [], {}, analizar_salida=sube)
    g = out["PAMP"]
    assert "SALIR" not in g["titular"] and g["vence"] == "2026-12-30" and not g["plazo_cumplido"]
    assert g["sugerida"] not in ("vender_todo", "vender_mitad") and any("estirado" in c for c in g["cambios_plazo"])
    # ya pasado el plazo y con los agentes en contra: no se estira y, si nada más manda, se sale (todo, no la mitad por regla)
    cae = lambda *a: {"accion": "vender_todo", "puntaje": -2, "texto": "", "alarma": 4400.0, "objetivo": 5000.0,
                      "a_favor": [], "en_contra": ["el gráfico sigue cayendo", "MACD negativo"]}
    out, av = S.armar([pos], pr, {}, [], [], {}, {}, date(2026, 12, 2), "13:00", [], {}, analizar_salida=cae)
    g = out["PAMP"]
    assert g["vence"] == "2026-12-02" and g["plazo_cumplido"] and g["sugerida"] != "vender_mitad"
    assert g["sugerida"] != "vender_todo" or "motivos para que baje" in g["por_que"]


def test_posicion_larga_no_sugiere_subir_la_alarma_para_asegurar_ganancia():
    """01/12: BYMA (posición a 3 meses, compra 196, stop del plan 147) tocó 209,75 el 30/11 y la mesa sugirió subir la
    alarma a 202,88 (la mitad de lo mejor que llegó a ganar); al otro día bajó a 202,25 y avisó 'salir'."""
    hoy = date(2026, 12, 1)
    v = _velas(date(2025, 11, 1), 250, 190, 0.0002)
    pos = {"ticker": "BYMA", "cantidad": 303, "precio": 196, "fecha": "2026-11-26", "propuesta_id": "c97", "objetivo_idea": 245,
           "alertas": [{"tipo": "baja", "nivel": 147.0, "moneda": "ARS", "nota": "Alarma de venta, stop del plan"}]}
    props = [{"id": "c97", "ticker": "BYMA", "linea": "posicion", "meses": 3, "decision": "pendiente",
              "plan": {"entrada": 196, "stop": 147, "objetivo": 245, "vence": "2027-02-24"}}]
    t = {"ultimo": 208, "grupo": "acciones", "variacion": 2.8, "maximo": 209.75, "fecha": f"{hoy.isoformat()}T10:50:00",
         "cierre_anterior": 202.25, "volumen": 10000}
    pr = P.para_cartera([pos], lambda tk: t, lambda tk: v, {}, props, {}, {}, None, [], hora="10:50")
    pr["BYMA"]["max_desde_compra"] = 209.75
    pr["BYMA"]["consejo"] = ""
    out, av = S.armar([pos], pr, {}, props, [], {}, {}, hoy, "10:50", [], {})
    g = out["BYMA"]
    assert g["sugerida"] == "mantener" and not any(o["accion"] == "subir_stop" for o in g["opciones"])
    # una posición corta con la misma suba sí sugiere cuidar la ganancia (eso no cambia)
    corta = {**pos, "propuesta_id": None, "vence": "2026-12-10"}
    pr = P.para_cartera([corta], lambda tk: t, lambda tk: v, {}, [], {}, {}, None, [], hora="10:50")
    pr["BYMA"]["max_desde_compra"] = 209.75
    pr["BYMA"]["consejo"] = ""
    out, av = S.armar([corta], pr, {}, [], [], {}, {}, hoy, "10:50", [], {})
    assert any(o["accion"] == "subir_stop" for o in out["BYMA"]["opciones"])


def test_rebote_bbar_2711_no_se_propone():
    """03/12: BBAR comprada el 27/11 como 'rebote en dólares' perdió 15% en 4 ruedas. La línea de posiciones se salteaba
    el tope de riesgo país para bancos, leyó el balance malo del 25/11 como 'sin impacto claro' e ignoró su ficha en frío."""
    from mesa.agentes.posiciones import frenos_caida
    ficha = {"historia": {"casos": 17, "mediana_pct": -14.2, "arriba": 29, "llega_obj": 12, "toca_stop": 24}}
    nots = ("Noticias de BBVA Argentina en los últimos 3 días (12), sin impacto claro: «Resultados: BBVA Argentina registró "
            "caídas de sus márgenes pero logró reducir la morosidad»; «Banco BBVA Argentina Q3 2026 Earnings Call Is Live")
    m = frenos_caida("rebote", "bancos", "acciones", 1067, 670, ficha, nots)
    assert len(m) == 3
    assert any("riesgo país" in x for x in m) and any("balance malo" in x for x in m) and any("-14.2%" in x for x in m)


def test_rebote_sin_frenos_se_sigue_proponiendo():
    from mesa.agentes.posiciones import frenos_caida
    ficha = {"historia": {"casos": 17, "mediana_pct": 3.1, "arriba": 58, "llega_obj": 20, "toca_stop": 10}}
    assert frenos_caida("rebote", "energia", "acciones", 1067, 670, ficha, "YPF anunció una nueva inversión en Vaca Muerta") == []
    # pocos casos parecidos: la historia del papel no alcanza para frenar
    assert frenos_caida("rebote", "energia", "acciones", 600, 670, {"historia": {"casos": 4, "mediana_pct": -9, "llega_obj": 0, "toca_stop": 50}}) == []
    # un balance bueno no frena
    assert frenos_caida("rebote", "bancos", "acciones", 600, 670, None, "Resultados: el banco mejoró sus márgenes y su ganancia") == []
    # los CEDEARs y las posiciones de 12 meses no pasan por estos frenos
    assert frenos_caida("rebote", "bancos", "cedears", 1067, 670, None, "") == []
    assert frenos_caida("graham", "bancos", "acciones", 1067, 670, None, "") == []


def test_ypfd_slv_1112_no_se_proponen_si_la_mesa_dice_que_no():
    """11/12: la línea de posiciones propuso YPFD y SLV con la ficha en 'entrada cara' y, en YPFD, el debate de las 11:00
    en 'Evitar' (0 a favor, 3 en contra). Ninguna posición se propone si la propia mesa la rechaza ese día."""
    from mesa.agentes.posiciones import frenos_mesa
    hoy = "2026-12-11"
    ficha = {"veredicto": "cara", "entrada_cara": ["desde precios así suele subir 14,4% en un mes y arriesgás 14,1% hasta el stop: no paga el riesgo"]}
    deb = {"fecha": hoy, "supervisor": {"veredicto": "evitar", "titulo": "Evitar: la mayoría de los analistas está en contra",
                                        "detalle": ["0 a favor, 3 en contra (puntaje -1.26)."]}}
    m = frenos_mesa(ficha, deb, hoy)
    assert len(m) == 2 and "evitar" in m[0] and "3 en contra" in m[0] and "entrada cara" in m[1]
    assert len(frenos_mesa(ficha, None, hoy)) == 1  # SLV: sin debate, igual la frena la ficha
    # debate de otro día no cuenta; ficha que acompaña y debate neutral no frenan
    assert frenos_mesa({"veredicto": "acompañan"}, {**deb, "fecha": "2026-12-10"}, hoy) == []
    assert frenos_mesa({"veredicto": "dudosos"}, {"fecha": hoy, "supervisor": {"veredicto": "neutral"}}, hoy) == []


def test_perdidas_1112_no_mas_de_dos_del_mismo_tema():
    """11/12: entre el 30/11 y el 04/12 se propusieron NVDA, TSM, NBIS y MRVL (chips/IA) como pánicos sueltos: eran una sola
    apuesta y cayeron juntas. Con dos papeles del mismo tema en cartera o propuestos, no se propone un tercero."""
    from mesa.agentes.posiciones import frenos_concentracion, tema
    assert tema("NVDA") == tema("MRVL") == "chips_ia" and tema("IBIT") == "cripto" and tema("YPFD") == tema("VIST") == "energia"
    assert frenos_concentracion("TSM", ["NVDA"]) == []           # 30/11: la segunda todavía entra
    m = frenos_concentracion("NBIS", ["NVDA", "TSM", "GGAL"])    # 02/12: la tercera no
    assert m and "chips/ia" in m[0] and "NVDA" in m[0] and "TSM" in m[0]
    assert frenos_concentracion("MRVL", ["NVDA", "TSM", "NBIS"])
    assert frenos_concentracion("IBIT", ["NVDA", "TSM", "NBIS"]) == []  # otro tema: no frena
    assert frenos_concentracion("VIST", ["YPFD", "PAMP"])                # energía ya tenía 2
    assert frenos_concentracion("NVDA", ["NVDA", "TSM"]) == []          # el mismo papel no cuenta contra sí
    assert frenos_concentracion("XYZQ", ["ABCD", "EFGH"]) == []         # tema desconocido: no frena


def test_revision_cartera_1112_sndk_y_dgcu2_tienen_tema():
    """11/12 (revisión completa de la cartera): SNDK (memorias para centros de datos) quedaba sin tema y el tope de 2
    no la contaba junto a NVDA/TSM/IREN; DGCU2 no estaba en emisores y no sumaba a las utilities locales."""
    from mesa.agentes.posiciones import frenos_concentracion, tema
    assert tema("SNDK") == "chips_ia" and frenos_concentracion("SNDK", ["NVDA", "TSM"])
    assert tema("DGCU2") == "utilities" and frenos_concentracion("DGCU2", ["METR", "TRAN"])


def test_revision_cartera_1112_plazo_sale_de_la_propuesta_cargada():
    """11/12: EDN/BYMA/TGSU2/SNDK (y COME/METR en "objetivo") vencían a las 20 ruedas aunque su plan era de 3 meses."""
    from datetime import date
    from mesa.agentes.seguimiento_cartera import _vence
    props = [{"id": "ee05", "ticker": "EDN", "decision": "posicion", "plan": {"vence": "2027-02-24"}, "seguimiento": {"estado": "objetivo"}}]
    v, motivo = _vence({"ticker": "EDN", "propuesta_id": "ee05"}, "EDN", props, [], date(2026, 11, 26))
    assert v == "2027-02-24" and "plan" in motivo
    v, motivo = _vence({"ticker": "EDN"}, "EDN", props, [], date(2026, 11, 26))
    assert "20 ruedas" in motivo  # sin propuesta_id, como antes


def test_spce_1412_panico_en_empresa_que_pierde_no_se_propone():
    """14/12: SPCE (Virgin Galactic) se propuso como pánico de Kostolany; la caída venía de su tercer atraso, quema de caja
    y venta de acciones nuevas. En 10 años, el pánico en empresas que dan pérdida no tuvo ventaja."""
    from mesa.agentes.posiciones import frenos_perdida
    m = frenos_perdida("panico", "cedears", {"eps_12m": -1.72})
    assert m and "pérdida" in m[0] and "-1,72" in m[0]
    assert frenos_perdida("panico", "cedears", {"eps_12m": 4.1}) == []   # gana plata: el pánico sigue valiendo
    assert frenos_perdida("panico", "cedears", None) == []                # sin datos no frena
    assert frenos_perdida("graham", "cedears", {"eps_12m": -1}) == []
    assert frenos_perdida("panico", "acciones", {"eps_12m": -1}) == []


def test_spce_1412_auditor_frena_panico_con_perdida():
    from datetime import date
    from mesa.agentes.auditor import revisar_propuesta
    p = {"ticker": "SPCE", "linea": "posicion", "tipo_posicion": "panico", "meses": 3, "hora": "11:30",
         "plan": {"entrada": 4217.5, "stop": 3163.12, "objetivo": 5061, "vence": "2027-03-14"}, "precio_al_proponer": 4217.5,
         "cantidad_sugerida": 7, "fundamentos": {"eps_12m": -1.72}}
    hs = revisar_propuesta(p, date(2026, 12, 14))
    assert any(x["regla"] == "panico_perdida" and x["grave"] for x in hs)
    p["fundamentos"] = {"eps_12m": 2.0}
    assert not any(x["regla"] == "panico_perdida" for x in revisar_propuesta(p, date(2026, 12, 14)))


def test_spce_1412_balance_con_perdida_no_es_bueno():
    """14/12: el analista de balances leyó 'balance bueno' a SPCE (perdió menos de lo esperado y ventas +219% sobre casi
    nada) y el MANTENER de las 14:50 decía 'Para seguir: balance bueno'. Un balance que sigue en pérdida es, como mucho, mixto."""
    from datetime import date
    from mesa.agentes import balances as bl
    d = {"sorpresas": [{"trimestre": "Sep 2026", "fecha": "2026-11-12", "eps": -0.39, "esperado": -0.44, "sorpresa_pct": 11.4}],
         "trimestres": [{"fin": "2026-06-30", "ventas": 0.135, "neta": -56.3}, {"fin": "2026-09-30", "ventas": 0.43, "neta": -59.2}]}
    r = bl.analizar(d, date(2026, 12, 14))
    assert r["veredicto"] == "mixto" and "sigue perdiendo plata" in r["frase"] and "balance mixto" in r["frase"]
    # una empresa que gana y mejora sigue siendo "bueno"
    d["trimestres"] = [{"fin": "2026-06-30", "ventas": 100.0, "neta": 10.0}, {"fin": "2026-09-30", "ventas": 130.0, "neta": 15.0}]
    assert bl.analizar(d, date(2026, 12, 14))["veredicto"] == "bueno"


def test_posiciones_1812_ficha_al_plazo_no_a_un_mes():
    """18/12: la ficha medía las posiciones de meses (alarma -25%) a UN mes: pedía +37,5% de suba típica en un mes y +50%
    hasta el máximo del año, y frenaba casi todo. Con plan de 63 ruedas se mide a 3 meses."""
    import random
    from mesa.agentes import ficha_frio as F
    random.seed(3)
    c, x = [], 100.0
    for i in range(400):
        x *= 1 + random.gauss(0.0012, 0.018)
        c.append(x)
    velas = [{"cierre": v} for v in c]
    pr = c[-1]
    plan = {"ticker": "XX", "entrada": pr, "stop": round(pr * 0.75, 2), "objetivo": round(pr * 1.2, 2)}
    corto = F.ficha(velas[:-1], pr, plan, {}, [])
    assert any("en un mes" in m and "25,0%" in m for m in corto["entrada_cara"])  # la vara de un mes frenaba
    largo = F.ficha(velas[:-1], pr, {**plan, "ruedas": 63}, {}, [])
    assert not any("en un mes" in m for m in largo["entrada_cara"])
    assert largo["subida"]["plazo_ruedas"] == 63 and "caida_tipica_pct" in largo["subida"]


def test_posiciones_1812_acciones_argentinas_siguen_con_la_vara_de_un_mes():
    """En acciones argentinas la prueba de 10 años dio mejor la vara de un mes (+1,4% contra +0,5%): no cambia."""
    import random
    from mesa.agentes import ficha_frio as F
    random.seed(3)
    c, x = [], 100.0
    for i in range(400):
        x *= 1 + random.gauss(0.0012, 0.018)
        c.append(x)
    pr = c[-1]
    plan = {"ticker": "XX", "entrada": pr, "stop": round(pr * 0.75, 2), "objetivo": round(pr * 1.2, 2), "ruedas": 63}
    f = F.ficha([{"cierre": v} for v in c[:-1]], pr, plan, {}, [], "acciones")
    assert any("en un mes" in m for m in f["entrada_cara"])
