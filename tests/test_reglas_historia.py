"""05/12: prueba histórica de las reglas de salida (reglas_historia) y que los analistas la lean como dato."""
from datetime import date, timedelta

from mesa.agentes import reglas_historia as R
from mesa.agentes import revision_manana as rm
from mesa.agentes import veredicto_alarma as va


def _velas(precios):
    d = date(2020, 1, 1)
    out = []
    for p in precios:
        d += timedelta(days=1)
        out.append({"fecha": d.isoformat(), "c": p, "h": p, "l": p, "o": p, "v": 100})
    return out


def _v(precios):
    return R._arrays(_velas(precios))


BASE = [100.0] * 60


def test_cae_y_se_recupera_la_alarma_al_toque_vende_abajo_y_el_plazo_no():
    pr = BASE + [100 - i * 1.5 for i in range(1, 21)] + [70 + i for i in range(1, 46)]  # cae 30% y vuelve
    v = _v(pr)
    pf, sp, ca = (R.simular(v, 59, r, 0) for r in ("plan_fijo", "solo_plazo", "con_analisis"))
    assert pf["motivo"] == "alarma" and -26 <= pf["ret"] <= -25
    assert sp["motivo"] == "plazo" and sp["ret"] > 0
    assert ca["motivo"] == "alarma con análisis" and ca["ret"] < -25  # bajando y debajo del promedio: el análisis confirma


def test_objetivo_vende_y_dejar_correr_sigue_si_sube():
    pr = BASE + [100 + i for i in range(1, 70)]
    v = _v(pr)
    pf, dc = R.simular(v, 59, "plan_fijo", 1.2), R.simular(v, 59, "dejar_correr", 1.2)
    assert pf["motivo"] == "objetivo" and abs(pf["ret"] - 23.8) < 0.01
    assert dc["ret"] > pf["ret"]


def test_al_vencer_en_suba_se_estira():
    pr = BASE + [100 * (1.002 ** i) for i in range(1, 130)]  # sube despacio: no llega al objetivo en 3 meses
    v = _v(pr)
    pf, es = R.simular(v, 59, "plan_fijo", 0), R.simular(v, 59, "estirar_si_sube", 0)
    assert pf["motivo"] == "plazo" and not pf["estirada"]
    assert es["estirada"] and es["ruedas"] > R.PLAZO and es["ret"] > pf["ret"]


def test_sin_historia_suficiente_no_simula():
    assert R.simular(_v(BASE + [100] * 10), 59, "plan_fijo") is None


def _res():
    import random
    random.seed(3)
    series = {}
    for k in range(8):
        p, pr = 10.0, []
        for _ in range(900):
            p *= 1 + random.gauss(0.0003, 0.03)
            pr.append(p)
        series[f"T{k}"] = _velas(pr)
    return R.armar(series, series, date(2022, 6, 1))


def test_armar_resume_todas_las_reglas_y_las_situaciones():
    res = _res()
    t = res["acciones"]["cualquiera"]["todas"]
    assert set(t) == set(R.REGLAS) and all(x["casos"] == t["plan_fijo"]["casos"] > 0 for x in t.values())
    assert t["stop_pegado"]["peor10"] > t["plan_fijo"]["peor10"]  # la alarma pegada corta las caídas grandes
    s = res["acciones"]["cualquiera"]["situaciones"]
    assert s["tocaron_alarma"]["casos"] > 0 and s["objetivo"]["casos"] > 0
    assert res["conclusiones"]


def test_dato_segun_situacion():
    res = _res()
    assert R.dato(None, "acciones", "alarma") == "" and R.dato(res, "letras", "alarma") == ""
    assert R.dato(res, "acciones", "alarma").startswith("📜 Prueba histórica (acciones argentinas")
    assert "dejarla correr" in R.dato(res, "cedears", "objetivo")
    assert R.situacion({"precio": 100}, 84) == "alarma" and R.situacion({"precio": 100, "objetivo_idea": 120}, 121) == "objetivo"
    assert R.situacion({"precio": 100}, 99, vence_ya=True) == "vence" and R.situacion({"precio": 100}, 99) == ""


def test_los_analistas_lo_leen_como_dato_sin_votar():
    res = _res()
    est = {"precios": {"EDN": {"ultimo": 800, "grupo": "acciones"}}, "senales": [], "seguimiento_cartera": {},
           "proyeccion_cartera": {}}
    c = {"ticker": "EDN", "precio": 1087}
    sin = va.diario("EDN", c, 800, est)
    con = va.diario("EDN", c, 800, {**est, "reglas_historia": res})
    assert "📜 Prueba histórica" in con["texto"] and "📜" not in sin["texto"]
    assert (con["veredicto"], con["motivos_salir"], con["motivos_seguir"]) == (sin["veredicto"], sin["motivos_salir"], sin["motivos_seguir"])
    inf = rm.armar([c], {**est, "reglas_historia": res}, date(2026, 12, 1))
    assert "📜 Prueba histórica" in inf["lineas"][0]
    largo = rm.armar([{**c, "largo_plazo": True}], {**est, "reglas_historia": res}, date(2026, 12, 1))
    assert "📜" not in largo["lineas"][0]


# ---------- juicio de salida diario y aprendizaje semanal ----------
def test_juicio_segun_el_caso():
    res = _res()
    c = {"ticker": "EDN", "precio": 1000, "objetivo_idea": 1250}
    assert R.juicio(res, c, 1300, "acciones")["juicio"] == "dejar_correr"
    assert R.juicio(res, c, 1300, "acciones", pesa="bajista")["juicio"] == "atento"
    assert R.juicio(res, c, 1050, "acciones", ruedas_al_vencer=2, pesa="alcista")["juicio"] == "estirar"
    assert R.juicio(res, c, 1050, "acciones", ruedas_al_vencer=2)["juicio"] == "salir_al_vencer"
    assert R.juicio(res, c, 820, "acciones")["juicio"] == "atento"
    j = R.juicio(res, c, 1050, "acciones")
    assert j["juicio"] == "seguir" and "📜 En la historia" in j["frase"]
    # "salir ya" solo con el ok del supervisor
    assert R.juicio(res, c, 820, "acciones", veredicto="salir")["juicio"] == "salir"
    assert all(R.juicio(res, c, p, "acciones")["juicio"] != "salir" for p in (500, 800, 1000, 1300))
    # largo plazo (YPFD) y renta fija: sin juicio de salida
    assert R.juicio(res, {**c, "largo_plazo": True}, 820, "acciones") is None
    assert R.juicio(res, c, 820, "letras") is None


def test_tipo_de_la_posicion():
    assert R.tipo_de({"plazo_motivo": "Posición de 3 meses (rebote en dólares)"}) == "rebote"
    assert R.tipo_de({"plazo_motivo": "pánico de Kostolany"}) == "panico"
    assert R.tipo_de({}) == "cualquiera"


def test_bbar_esperando_recuperar_no_recibe_juicio():
    est = {"precios": {"BBAR": {"ultimo": 4800, "grupo": "acciones"}}, "senales": [], "seguimiento_cartera": {},
           "proyeccion_cartera": {}, "reglas_historia": _res()}
    c = {"ticker": "BBAR", "precio": 5696.59, "cantidad": 22, "hasta_recuperar": True}
    assert va.esperando(c, 4800)
    assert va.diario("BBAR", c, 4800, est)["juicio"] is None


def test_anotar_y_evaluar_los_juicios():
    j = R.anotar([], "2026-11-20", [{"ticker": "AAA", "juicio": "seguir", "precio": 100, "grupo": "acciones"},
                                    {"ticker": "BBB", "juicio": "atento", "precio": 100, "grupo": "acciones"}])
    j = R.anotar(j, "2026-11-20", [{"ticker": "AAA", "juicio": "seguir", "precio": 101, "grupo": "acciones"}])
    assert len(j) == 2 and next(x for x in j if x["ticker"] == "AAA")["precio"] == 101
    def velas(tk):
        p = 110 if tk == "AAA" else 105
        return [{"fecha": f"2026-11-{d}", "cierre": p} for d in range(21, 30)]
    ev = R.evaluar(j, velas)["por_juicio"]
    assert ev["seguir"] == {"casos": 1, "acierto": 100, "mov_prom": 8.91}
    assert ev["atento"]["acierto"] == 0  # dijo atento y subió
    lin = R.lineas_informe(_res(), {"por_juicio": ev}, date(2026, 12, 4))
    assert lin[0].startswith("🚪 Salidas") and any("📜 Prueba de reglas" in l for l in lin)


def test_en_vivo_se_suma_al_juicio_con_casos_suficientes():
    ev = {"por_juicio": {"seguir": {"casos": 12, "acierto": 58, "mov_prom": 1.0}}}
    j = R.juicio(_res(), {"ticker": "X", "precio": 100}, 101, "cedears", ev=ev)
    assert "En vivo, este juicio acertó 58 de cada 100" in j["frase"]


def test_revision_de_la_manana_trae_y_anota_el_juicio():
    est = {"precios": {"PAMP": {"ultimo": 4545, "grupo": "acciones"}, "YPFD": {"ultimo": 7900, "grupo": "acciones"}},
           "senales": [], "seguimiento_cartera": {}, "proyeccion_cartera": {}, "reglas_historia": _res()}
    inf = rm.armar([{"ticker": "PAMP", "precio": 4290, "objetivo_idea": 5300},
                    {"ticker": "YPFD", "precio": 11000, "largo_plazo": True}], est, date(2026, 12, 1))
    pamp = next(l for l in inf["lineas"] if "PAMP" in l)
    ypfd = next(l for l in inf["lineas"] if "YPFD" in l)
    assert "🚪 Salida: SEGUIR" in pamp and "🚪" not in ypfd
    assert [x["ticker"] for x in inf["juicios"]] == ["PAMP"] and inf["juicios"][0]["juicio"] == "seguir"
    assert "MANTENER" in pamp  # el juicio no cambia la acción del día
