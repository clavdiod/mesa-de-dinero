from datetime import date

from mesa import ronda


class Ctx:
    fecha, hora = date(2026, 10, 22), "12:30"
    def titulo(self, tk):
        return {"IREN": {"ultimo": 3470, "minimo": 3400, "maximo": 3600}}.get(tk)


class A(dict):
    def put(self, k, v): self[k] = v


def test_alertas_de_nivel(monkeypatch):
    monkeypatch.setattr(ronda.gratis, "yahoo_varios", lambda tks, prepost=False: {"IREN": {"precio": 24.9}})
    lista = [{"ticker": "IREN", "alertas": [{"id": "a", "tipo": "baja", "nivel": 25.6, "moneda": "USD"},
                                            {"id": "b", "tipo": "sube", "nivel": 27.5, "moneda": "USD"},
                                            {"id": "c", "tipo": "baja", "nivel": 3450, "moneda": "ARS"}]}]
    al = A()
    out = ronda._alertas_niveles(Ctx(), lista, al, False)
    assert {x["id"] for x in out} == {"a", "c"} and "bajó de US$" in out[0]["texto"]
    assert ronda._alertas_niveles(Ctx(), lista, al, False) == []   # avisa una sola vez


def test_alarma_creada_hoy_no_suena_con_el_minimo_de_antes():
    """25/11: METR, alarma subida a 1.737,5 después de la caída de las 13:10; sonó con el mínimo del día y el precio en 1.801."""
    class C(Ctx):
        def titulo(self, tk):
            return {"METR": {"ultimo": 1801, "minimo": 1630, "maximo": 1830}}.get(tk)
    hoy = C.fecha.isoformat()
    cart = [{"ticker": "METR", "alertas": [{"id": "n", "tipo": "baja", "nivel": 1737.5, "moneda": "ARS", "creada": hoy},
                                           {"id": "v", "tipo": "baja", "nivel": 1700, "moneda": "ARS", "creada": "2026-10-01"}]}]
    out = ronda._alertas_niveles(C(), cart, A(), False)
    assert [x["id"] for x in out] == ["v"]


def test_respaldo_atrasado_no_corre_con_el_mercado_cerrado():
    """25/11: el respaldo de las 17:52 corrió a las 19:26 y mandó al celular la revisión del día otra vez."""
    from datetime import datetime
    assert ronda.respaldo_tarde(datetime(2026, 11, 25, 19, 26))
    assert not ronda.respaldo_tarde(datetime(2026, 11, 25, 17, 52))
    assert not ronda.respaldo_tarde(datetime(2026, 11, 25, 12, 0))


def test_alarma_subida_a_mano_avisa_para_revisar_no_para_salir():
    """02/12: METR "bajó de $1.834 (ahora $1.832). Stop (lo subiste el 30/11): salir." con la alarma del plan en 1.252,5."""
    class C(Ctx):
        def titulo(self, tk):
            return {"METR": {"ultimo": 1832, "minimo": 1830, "maximo": 1900}}.get(tk)
    al = A({"registro/propuestas": [{"id": "p1", "plan": {"stop": 1252.5}}]})
    cart = [{"ticker": "METR", "propuesta_id": "p1", "alertas": [
        {"id": "s", "tipo": "baja", "nivel": 1834, "moneda": "ARS", "creada": "2026-11-30", "nota": "Stop (lo subiste el 30/11): salir."}]}]
    out = ronda._alertas_niveles(C(), cart, al, False)
    assert len(out) == 1 and "salir" not in out[0]["texto"] and "Stop" not in out[0]["texto"]
    assert "subiste el 30/11" in out[0]["texto"] and "1.252,5" in out[0]["texto"]


def test_alarma_subida_a_mano_debajo_del_plan_sigue_diciendo_salir():
    class C(Ctx):
        def titulo(self, tk):
            return {"METR": {"ultimo": 1200, "minimo": 1200, "maximo": 1210}}.get(tk)
    cart = [{"ticker": "METR", "alertas": [
        {"id": "p", "tipo": "baja", "nivel": 1252.5, "moneda": "ARS", "nota": "Alarma de venta del plan."},
        {"id": "s", "tipo": "baja", "nivel": 1834, "moneda": "ARS", "creada": "2026-11-30", "nota": "Stop (lo subiste el 30/11): salir."}]}]
    out = ronda._alertas_niveles(C(), cart, A(), False)
    assert any("salir" in x["texto"] for x in out if x["id"] == "s")


def test_alarma_subida_al_llegar_al_objetivo_es_del_plan_y_dice_salir():
    class C(Ctx):
        def titulo(self, tk):
            return {"COME": {"ultimo": 36, "minimo": 36, "maximo": 37}}.get(tk)
    cart = [{"ticker": "COME", "alertas": [
        {"id": "p", "tipo": "baja", "nivel": 25.68, "moneda": "ARS", "nota": "Alarma de venta del plan."},
        {"id": "s", "tipo": "baja", "nivel": 36.09, "moneda": "ARS", "nota": "Stop (lo subiste el 02/12): salir.", "dejar_correr": True}]}]
    out = ronda._alertas_niveles(C(), cart, A(), False)
    assert any("salir" in x["texto"] for x in out if x["id"] == "s")


def _dgcu2(ultimo):
    class C(Ctx):
        fecha = date(2026, 12, 3)
        def titulo(self, tk):
            return {"DGCU2": {"ultimo": ultimo, "minimo": ultimo, "maximo": 1370}}.get(tk)
    cart = [{"ticker": "DGCU2", "precio": 1205, "alertas": [
        {"id": "p", "tipo": "baja", "nivel": 1110, "moneda": "ARS", "creada": "2026-11-19", "nota": "Alarma de venta (-7,9% de tu compra)."},
        {"id": "s", "tipo": "baja", "nivel": 1358.3, "moneda": "ARS", "creada": "2026-12-03", "nota": "Stop (lo subiste el 03/12): salir.",
         "dejar_correr": True}]}]
    return C(), cart


def test_alarma_no_dice_salir_sin_el_analisis_y_el_supervisor():
    """03/12 (DGCU2 "bajó de $1.358,30 (ahora $1.350,00). Stop (lo subiste el 03/12): salir."; Clau: "antes de salir merece
    un análisis detallado de todos los agentes y ok del supervisor, y aviso con o sin ok, pero no salir y listo")."""
    from mesa.agentes import veredicto_alarma as va
    ctx, cart = _dgcu2(1350)
    est = {"opinion_cartera": {"DGCU2": {"a_favor": ["Técnico", "Acciones", "Historiador"], "en_contra": []}}}
    deb = {"alcista": "Sigue en tendencia", "bajista": "Puede devolver", "pesa": "alcista", "por_que": "más a favor"}
    out = ronda._alertas_niveles(ctx, cart, A(), False, analisis=lambda it, p, n: va.analizar("DGCU2", it, p, n, est, {}, deb))
    t = out[0]["texto"]
    assert "Stop (lo subiste" not in t and "sin ok" in t and "Supervisor" in t
    assert "+12" in t and "Técnico" in t and "pesa más lo alcista" in t  # explica qué miró y cuánto va ganando
    assert "1.317,55" in t  # segunda línea: 3% debajo


def test_sin_ok_vuelve_a_analizar_en_la_segunda_linea():
    from mesa.agentes import veredicto_alarma as va
    est = {"opinion_cartera": {"DGCU2": {"a_favor": ["Técnico", "Acciones"], "en_contra": []}}}
    deb = {"alcista": "a", "bajista": "b", "pesa": "alcista"}
    an = lambda it, p, n: va.analizar("DGCU2", it, p, n, est, {}, deb)
    al = A()
    ctx, cart = _dgcu2(1350)
    assert len(ronda._alertas_niveles(ctx, cart, al, False, analisis=an)) == 1
    assert ronda._alertas_niveles(ctx, cart, al, False, analisis=an) == []        # no repite en el mismo nivel
    ctx2, _ = _dgcu2(1310)
    out = ronda._alertas_niveles(ctx2, cart, al, False, analisis=an)
    assert len(out) == 1 and "segunda línea" in out[0]["texto"] and "1.358,30" in out[0]["texto"] and "vuelve a analizar" not in out[0]["texto"]
    assert ronda._alertas_niveles(ctx2, cart, al, False, analisis=an) == []       # y una sola vez


def test_con_motivos_para_bajar_el_supervisor_da_el_ok():
    from mesa.agentes import veredicto_alarma as va
    ctx, cart = _dgcu2(1350)
    est = {"opinion_cartera": {"DGCU2": {"a_favor": [], "en_contra": ["Técnico", "Volumen"]}},
           "senales": [{"agente": "hechos_emisor", "ticker": "DGCU2", "direccion": -1, "fuerza": 0.6, "texto": "Renunció el directorio"}]}
    out = ronda._alertas_niveles(ctx, cart, A(), False, analisis=lambda it, p, n: va.analizar("DGCU2", it, p, n, est, {}, None))
    t = out[0]["texto"]
    assert "ok para salir" in t and "Renunció el directorio" in t and "Es la alarma de tu plan para dejar correr" in t


def test_largo_plazo_no_dice_salir():
    from mesa.agentes import veredicto_alarma as va
    v = va.analizar("YPFD", {"ticker": "YPFD", "largo_plazo": True}, 40000, 41000)
    assert not v["ok"] and v["veredicto"] == "mantener"


class _CtxV:
    fecha = date(2026, 12, 3)
    def __init__(self, hora, var=-4.2, ultimo=1360):
        self.hora, self.var, self.ultimo = hora, var, ultimo
    def titulo(self, tk):
        return {"DGCU2": {"ultimo": self.ultimo, "variacion": self.var, "grupo": "acciones"}}.get(tk)


import pytest


@pytest.fixture(autouse=True)
def _sin_red(monkeypatch):
    from mesa.agentes import veredicto_alarma as va
    monkeypatch.setattr(va, "extras_de", lambda almacen, tk, hoy: {})


def _est_dgcu2(**kw):
    e = {"senales": [], "opinion_cartera": {"DGCU2": {"a_favor": ["Técnico"], "en_contra": []}},
         "proyeccion_cartera": {"DGCU2": {"potencial_pct": 23.5, "objetivo": 1680, "fuente_objetivo": "técnico"}},
         "seguimiento_cartera": {}}
    e.update(kw)
    return e


def test_alarmas_de_la_cartera_no_avisan_y_decidir_no_sugiere_subirlas():
    """03/12 (Clau: "no me interesan mis alarmas, me interesa el análisis diario de todos los analistas más las noticias")."""
    seg = {"DGCU2": {"sugerida": "subir_stop", "opciones": [{"accion": "mantener"}, {"accion": "subir_stop", "sugerida": True}]}}
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    av, nuevos = ronda._veredictos_cartera(_CtxV("12:40"), A(), cart, date(2026, 12, 3), seg,
                                           [{"ticker": "DGCU2 (decidir)", "texto": "subí la alarma"}], _est_dgcu2(), None, False)
    assert seg["DGCU2"]["sugerida"] == "mantener" and av == [] and nuevos == []
    assert "le ven +24% de recorrido" in seg["DGCU2"]["por_que"]


def test_noticia_de_la_empresa_se_avisa_en_la_misma_ronda_una_vez():
    """Clau: "si a las 13:15 sale una noticia y me la avisan a las 15, ahí perdí"."""
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    est = _est_dgcu2(senales=[{"agente": "hechos_emisor", "ticker": "DGCU2", "direccion": 1, "fuerza": 0.5, "texto": "ENARGAS aprueba suba de tarifas"}])
    al = A()
    _, n1 = ronda._veredictos_cartera(_CtxV("12:15"), al, cart, date(2026, 12, 3), {}, [], est, None, False)
    assert len(n1) == 1 and "ENARGAS" in n1[0]["texto"] and "MANTENER" in n1[0]["texto"]
    _, n2 = ronda._veredictos_cartera(_CtxV("12:25"), al, cart, date(2026, 12, 3), {}, [], est, None, False)
    assert n2 == []


def test_caida_fuerte_dispara_el_analisis_y_veredicto_del_dia_a_las_13():
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    al = A()
    _, n1 = ronda._veredictos_cartera(_CtxV("12:15", var=-9), al, cart, date(2026, 12, 3), {}, [], _est_dgcu2(), None, False)
    assert len(n1) == 1 and "Cae -9,0%" in n1[0]["texto"]
    _, n2 = ronda._veredictos_cartera(_CtxV("13:05", var=-9), al, cart, date(2026, 12, 3), {}, [], _est_dgcu2(), None, False)
    assert len(n2) == 1 and n2[0]["ticker"] == "🧑‍⚖️ Veredicto del día" and "Todo para mantener" in n2[0]["texto"]


def test_salir_solo_con_ok_del_supervisor_y_se_avisa():
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    est = _est_dgcu2(opinion_cartera={"DGCU2": {"a_favor": [], "en_contra": ["Técnico", "Volumen"]}},
                     proyeccion_cartera={"DGCU2": {"potencial_pct": -2, "objetivo": 1330}})
    seg = {"DGCU2": {"sugerida": "vender_todo", "por_que": "x", "opciones": []}}
    av, n = ronda._veredictos_cartera(_CtxV("12:15"), A(), cart, date(2026, 12, 3), seg,
                                      [{"ticker": "DGCU2 (VENDER)", "texto": "🚨"}], est, None, False)
    assert seg["DGCU2"]["sugerida"] == "vender_todo" and len(av) == 1
    assert len(n) == 1 and n[0]["texto"].startswith("🚨") and "SALIR (✅ ok del supervisor)" in n[0]["texto"]


def _est_bbar_salir():
    # los analistas ven claramente más motivos para salir (como BBAR el 03/12)
    return _est_dgcu2(opinion_cartera={"DGCU2": {"a_favor": [], "en_contra": ["Técnico", "Volumen"]}},
                      proyeccion_cartera={"DGCU2": {"potencial_pct": -2, "objetivo": 1330}})


def test_hasta_recuperar_no_dice_salir_antes_de_recuperar():
    """03/12 (Clau, BBAR): "la voy a mantener hasta recuperar"."""
    from mesa.agentes import veredicto_alarma as va
    c = {"ticker": "DGCU2", "precio": 1205, "cantidad": 100, "gastos_compra": 300, "hasta_recuperar": True}
    assert va.precio_recupero(c) == 1208  # compra + gastos por acción
    v = va.diario("DGCU2", c, 1100, _est_bbar_salir())
    assert v["veredicto"] == "mantener" and "hasta recuperar" in v["texto"]
    seg = {"DGCU2": {"sugerida": "vender_todo", "por_que": "x", "opciones": []}}
    av, n = ronda._veredictos_cartera(_CtxV("12:15", var=-2, ultimo=1100), A(), [c], date(2026, 12, 3), seg,
                                      [{"ticker": "DGCU2 (VENDER)", "texto": "🚨"}], _est_bbar_salir(), None, False)
    assert seg["DGCU2"]["sugerida"] == "mantener" and av == [] and not any("🚨" in x["texto"] for x in n)
    # una noticia grave de la empresa se avisa igual (ATENTO, no salir)
    v2 = va.supervisor_diario(["más agentes en contra", "x"], [], False, True, 1208)
    assert v2["veredicto"] == "atento" and not v2["ok"]


def test_hasta_recuperar_avisa_al_recuperar_y_sigue_como_el_resto():
    """El día que recupera: análisis completo y aviso; desde ahí la marca se saca y decide el análisis diario."""
    c = {"ticker": "DGCU2", "precio": 1205, "cantidad": 100, "hasta_recuperar": True}
    al = A()
    al.put("usuario/cartera", [dict(c)])
    _, n = ronda._veredictos_cartera(_CtxV("12:15", var=3, ultimo=1210), al, [c], date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    rec = [x for x in n if x["ticker"] == "DGCU2 (recuperó)"]
    assert len(rec) == 1 and "Recuperó tu compra" in rec[0]["texto"] and "SALIR" in rec[0]["texto"]
    guardada = al.get("usuario/cartera")[0]
    assert "hasta_recuperar" not in guardada and guardada["recuperada"] == "2026-12-03"


# ---------- 05/12: aviso de salida al cierre y confirmación a la apertura ----------
def _salida(n):
    return [x for x in n if x["ticker"] in ("🌇 Salida para mañana", "🔔 Confirmación de salida")]


def test_al_cierre_avisa_de_que_salir_y_a_la_apertura_confirma_con_precio():
    """Clau: "un día antes con el cierre me avisás si tengo que salir, y al día siguiente con la apertura me frenás
    y me decís no vendas, o si no vendé hoy a tanto"."""
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    al = A()
    _, n0 = ronda._veredictos_cartera(_CtxV("16:30", var=-2), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    assert _salida(n0) == []  # antes del cierre no hay pre-aviso
    _, n1 = ronda._veredictos_cartera(_CtxV("16:45", var=-2), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    s1 = _salida(n1)
    assert len(s1) == 1 and s1[0]["ticker"] == "🌇 Salida para mañana" and "DGCU2" in s1[0]["texto"]
    _, n1b = ronda._veredictos_cartera(_CtxV("16:55", var=-2), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    assert _salida(n1b) == []  # una vez por día
    # al día siguiente, antes de la apertura no confirma; después, sí y una sola vez
    _, n2 = ronda._veredictos_cartera(_CtxV("11:00", var=0, ultimo=1340), al, cart, date(2026, 12, 4), {}, [], _est_bbar_salir(), None, False)
    assert _salida(n2) == []
    _, n3 = ronda._veredictos_cartera(_CtxV("11:10", var=0, ultimo=1340), al, cart, date(2026, 12, 4), {}, [], _est_bbar_salir(), None, False)
    s3 = _salida(n3)
    assert len(s3) == 1 and "VENDÉ HOY a $1.340" in s3[0]["texto"] and s3[0]["texto"].startswith("🔔 Apertura: vendé hoy DGCU2")
    _, n4 = ronda._veredictos_cartera(_CtxV("11:20", var=0, ultimo=1340), al, cart, date(2026, 12, 4), {}, [], _est_bbar_salir(), None, False)
    assert _salida(n4) == []


def test_si_cambia_a_la_apertura_frena_la_venta():
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    al = A()
    ronda._veredictos_cartera(_CtxV("16:45", var=-2), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    _, n = ronda._veredictos_cartera(_CtxV("11:10", var=3, ultimo=1400), al, cart, date(2026, 12, 4), {}, [], _est_dgcu2(), None, False)
    s = _salida(n)
    assert len(s) == 1 and "NO VENDAS" in s[0]["texto"] and "VENDÉ" not in s[0]["texto"]


def test_sin_motivos_para_salir_no_hay_aviso_al_cierre():
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158}]
    _, n = ronda._veredictos_cartera(_CtxV("16:45", var=1), A(), cart, date(2026, 12, 3), {}, [], _est_dgcu2(), None, False)
    assert _salida(n) == []


def test_largo_plazo_nunca_recibe_aviso_de_salida():
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158, "largo_plazo": True}]
    _, n = ronda._veredictos_cartera(_CtxV("16:45", var=-2), A(), cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    assert _salida(n) == []


def test_vender_en_rebote_avisa_vender_una_vez_si_la_mesa_lo_confirma():
    """14/12 (Clau, SPCE: "avisame, decime VENDER"): decidió salir en un rebote. 17/12 (Clau: "siempre y cuando analices
    previamente si las condiciones del mercado lo consideran; en caso de mantener no hace nada"): al llegar al nivel analiza
    la mesa; solo si no dice mantener sale VENDER, una sola vez, y la marca pasa a vender_avisado."""
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158, "vender_en": {"sube": 1300, "baja": 1100, "motivo": "Decidiste salir."}}]
    al = A()
    al.put("usuario/cartera", [dict(cart[0])])
    _, n0 = ronda._veredictos_cartera(_CtxV("12:15", var=1, ultimo=1250), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    assert not any("VENDER" in x["ticker"] for x in n0)
    _, n1 = ronda._veredictos_cartera(_CtxV("12:25", var=4, ultimo=1310), al, cart, date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    ve = [x for x in n1 if x["ticker"] == "DGCU2 (VENDER)"]
    assert len(ve) == 1 and "🚨 VENDER DGCU2" in ve[0]["texto"] and "rebote" in ve[0]["texto"] and "la mesa lo confirma" in ve[0]["texto"]
    guardada = al.get("usuario/cartera")[0]
    assert "vender_en" not in guardada and guardada["vender_avisado"]["sube"] == 1300
    assert guardada["vender_avisado"]["analisis"]["veredicto"] in ("salir", "atento")
    _, n2 = ronda._veredictos_cartera(_CtxV("12:35", var=4, ultimo=1310), al, al.get("usuario/cartera"), date(2026, 12, 3), {}, [], _est_bbar_salir(), None, False)
    assert not any("VENDER" in x["ticker"] for x in n2)
    from mesa.agentes import veredicto_alarma as va
    assert va.vender_en({"vender_en": {"sube": 1300, "baja": 1100}}, 1090) == "baja"
    assert va.vender_en({"vender_en": {"sube": 1300, "baja": 1100}}, 1200) is None
    assert va.vender_en({}, 5000) is None


def test_vender_en_con_la_mesa_en_mantener_no_avisa():
    """17/12: llegó al precio pero la mesa dice mantener: no hay VENDER, la marca sigue y queda anotado el análisis.
    Ese día no se vuelve a analizar en cada ronda."""
    cart = [{"ticker": "DGCU2", "precio": 1205, "cantidad": 158, "mantener_decidido": "2026-12-01",
             "vender_en": {"sube": 1300, "baja": 1100, "motivo": "Decidiste salir."}}]
    al = A()
    al.put("usuario/cartera", [dict(cart[0])])
    _, n1 = ronda._veredictos_cartera(_CtxV("12:25", var=4, ultimo=1310), al, cart, date(2026, 12, 3), {}, [], _est_dgcu2(), None, False)
    assert not any("VENDER" in x["ticker"] for x in n1)
    guardada = al.get("usuario/cartera")[0]
    assert "vender_avisado" not in guardada and guardada["vender_en"]["analisis"]["veredicto"] == "mantener"
    assert "ve_mantener" in al.get("cartera/veredicto_dia")["disparos"]["DGCU2"]


def test_vender_en_se_menciona_en_el_veredicto_diario():
    from mesa.agentes import veredicto_alarma as va
    v = va.diario("SPCE", {"ticker": "SPCE", "precio": 4192.5, "vender_en": {"sube": 4100, "baja": 3163.12}}, 3780, {})
    assert "te aviso VENDER si llega a 4.100" in v["linea"] and "3.163,12" in v["linea"]
