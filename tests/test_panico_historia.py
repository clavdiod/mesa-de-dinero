"""14/12/2026 (Clau: "en qué casos ante pánico subió, para evaluar si comprar o no"): la línea de posiciones propone un
pánico o rebote solo si los casos parecidos de la historia tuvieron ventaja."""
from datetime import date

from mesa.agentes import panico_historia as PH


def _sec():
    # eps trimestrales publicados (publicado, fin, valor) y acciones en circulación
    eps = [("2025-02-10", "2024-12-31", 0.5), ("2025-05-10", "2025-03-31", 0.4), ("2025-08-10", "2025-06-30", 0.3),
           ("2025-11-10", "2025-09-30", 0.2), ("2026-02-10", "2025-12-31", -0.9), ("2026-05-10", "2026-03-31", -1.0)]
    acc = [("2025-02-10", "2024-12-31", 100.0), ("2026-05-10", "2026-03-31", 125.0)]
    return {"eps": eps, "acc": acc}


def test_estado_empresa_usa_solo_lo_publicado_hasta_ese_dia():
    e = PH.estado_empresa(_sec(), "2025-12-20")
    assert e["eps_12m"] == 1.4 and e["pierde"] is False and e["balance_mes"] is False
    e = PH.estado_empresa(_sec(), "2026-05-20")
    assert e["pierde"] is True and e["diluye"] is True and e["balance_mes"] is True and e["balance_peor"] is True
    assert PH.estado_empresa(None, "2026-05-20")["pierde"] is None


def test_rasgos_separan_mercado_que_cae_de_papel_solo():
    c = [100.0] * 260 + [100 - k for k in range(1, 21)]
    v = [1.0] * 260 + [2.0] * 20
    i = len(c) - 1
    r = PH.rasgos(c, v, i, "2026-12-01", c[i] / c[i - 20] - 1, 2.0, "cedears", "panico",
                  {"eps_12m": 2.0, "pierde": False, "balance_mes": False}, -0.07, "chips_ia")
    assert r["contexto"] == "cae_mercado" and r["motivo"] == "mercado" and r["gana"] == "gana" and r["caida"] == "10-20"
    r = PH.rasgos(c, v, i, "2026-12-01", -0.25, 2.0, "cedears", "panico", {"eps_12m": -1.0, "pierde": True, "diluye": True}, 0.01)
    assert r["contexto"] == "solo_papel" and r["gana"] == "pierde_emite" and r["valuacion"] == "pierde" and r["caida"] == "20-30"


def _caso(tk, fecha, ret, stop=False, **kw):
    return {"tk": tk, "fecha": fecha, "mercado": "cedears", "tipo": "panico", "ret": ret, "stop": stop, **kw}


def _guardado():
    casos = []
    for k in range(40):  # mercado que cae, empresas que ganan: suben
        casos.append(_caso(f"G{k % 15}", "2018-01-01" if k % 2 else "2023-01-01", 9.0, gana="gana", contexto="cae_mercado"))
    for k in range(40):  # papel solo, empresas que pierden: no
        casos.append(_caso(f"P{k % 15}", "2018-01-01" if k % 2 else "2023-01-01", -3.0, stop=k % 3 == 0, gana="pierde", contexto="solo_papel"))
    base = {"cedears": {"casos": 1000, "mediana": 1.2, "promedio": 3.0, "stop": 10, "mitad1": 2.3, "mitad2": 0.4}}
    return {"fecha": "2026-12-14", "base": base, "casos": casos}


def test_evaluar_propone_solo_el_grupo_con_ventaja():
    g = _guardado()
    ok = PH.evaluar({"mercado": "cedears", "tipo": "panico", "gana": "gana", "contexto": "cae_mercado"}, g)
    assert ok["ok"] and ok["seg"]["casos"] == 40
    no = PH.evaluar({"mercado": "cedears", "tipo": "panico", "gana": "pierde", "contexto": "solo_papel"}, g)
    assert not no["ok"] and "-3" in no["motivo"]


def test_sin_historia_no_se_propone():
    ev = PH.evaluar({"mercado": "cedears", "tipo": "panico"}, None)
    assert not ev["ok"] and "sin prueba" in ev["motivo"]


def test_ventaja_exige_dos_mitades_y_pocas_alarmas():
    base = {"mediana": 1.2, "promedio": 3.0, "stop": 10, "mitad1": 2.3, "mitad2": 0.4}
    s = {"casos": 100, "papeles": 30, "mediana": 9.5, "promedio": 11.8, "stop": 23, "mitad1": 10.4, "mitad2": 7.4}
    assert not PH.ventaja(s, base)[0]  # sube, pero 23 de cada 100 tocaron -25%
    s.update(stop=15, mitad2=-1.0)
    assert not PH.ventaja(s, base)[0]  # solo funcionó en la primera mitad
    s.update(mitad2=4.0)
    assert PH.ventaja(s, base)[0]


def test_auditor_frena_panico_sin_prueba_historica():
    from mesa.agentes.auditor import revisar_propuesta
    p = {"ticker": "NVDA", "linea": "posicion", "tipo_posicion": "panico", "meses": 3, "hora": "11:30",
         "plan": {"entrada": 100.0, "stop": 75.0, "objetivo": 120.0, "vence": "2027-03-14"}, "precio_al_proponer": 100.0,
         "cantidad_sugerida": 7}
    hs = revisar_propuesta(p, date(2026, 12, 14))
    assert any(x["regla"] == "panico_sin_ventaja" and x["grave"] for x in hs)
    p["historia_panico"] = {"ok": True}
    assert not any(x["regla"] == "panico_sin_ventaja" for x in revisar_propuesta(p, date(2026, 12, 14)))
