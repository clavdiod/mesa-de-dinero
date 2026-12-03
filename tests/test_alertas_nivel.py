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
