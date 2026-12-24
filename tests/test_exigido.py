import json
from datetime import date

from mesa.agentes import exigido as X


def _a(anio, v, dias=("01-01", "12-31")):
    return {"start": f"{anio}-{dias[0]}", "end": f"{anio}-{dias[1]}", "filed": f"{anio + 1}-02-20", "val": v}


def _g(**k):
    un = {"WeightedAverageNumberOfDilutedSharesOutstanding": "shares"}
    return {c: {"units": {un.get(c, "USD"): xs}} for c, xs in k.items()}


ACC = "WeightedAverageNumberOfDilutedSharesOutstanding"


def _sana(acciones=None, **extra):
    a = acciones or {}
    return _g(NetIncomeLoss=[_a(y, 200e6 * 1.1 ** (y - 2022)) for y in range(2022, 2026)],
              Revenues=[_a(y, 1e9 * 1.05 ** (y - 2022)) for y in range(2022, 2026)],
              NetCashProvidedByUsedInOperatingActivities=[_a(2025, 360e6)],
              PaymentsToAcquirePropertyPlantAndEquipment=[_a(2025, 60e6)],
              **{ACC: [_a(y, a.get(y, 100e6)) for y in range(2022, 2026)]}, **extra)


def test_da_lo_mismo_que_la_guia():
    for crec, v in ((.10, 59.14), (.20, 87.82), (.30, 127.22)):
        assert abs(X.valor(3, crec) - v) < 0.01
    for tasa, crec in ((.08, .143), (.09, .191), (.10, .234)):
        assert abs(X.exige(100, 3, tasa) - crec) < 0.0006


def test_exige_en_los_bordes():
    assert X.exige(100, 0) is None and X.exige(100, -2) is None and X.exige(100, None) is None and X.exige(0, 3) is None
    assert X.exige(1e6, 1) == X.MAX and X.exige(0.5, 10) == X.MIN
    assert X.exige(20, 3) < 0


def test_base_por_accion():
    b = X.base(_sana(), "2025-12-31")
    assert b == {"ventas_3a": .05, "ganancia_3a": .1, "caja_accion": 3.0}
    assert X.base(_sana(ShareBasedCompensation=[_a(2025, 100e6)]), "2025-12-31")["caja_accion"] == 2.0  # el pago en acciones es un costo
    rec = X.base(_sana({2022: 110e6}), "2025-12-31")  # recompró 9%: por acción creció más
    assert rec["ganancia_3a"] > .13
    assert X.base(_sana({2022: 10e6}), "2025-12-31")["ganancia_3a"] == .1  # desdoblamiento 10 a 1: no ajusta


def test_sin_inversion_no_supone_cero_y_no_mira_el_futuro():
    g = _sana(); del g["PaymentsToAcquirePropertyPlantAndEquipment"]
    assert "caja_accion" not in X.base(g, "2025-12-31")
    assert X.base(_sana(), "2024-12-31", "2025-12-31").get("caja_accion") is None  # la caja de 2025 se publicó después


def test_bancos_y_perdidas_no_se_miden():
    b = X.base(_sana(Deposits=[{"end": "2025-12-31", "filed": "2026-02-20", "val": 5e9}]), "2025-12-31")
    e = X.evaluar({"eps_12m": 5, "crec_base": b}, 100)
    assert e == {"motivo": "financiera"} and X.frase(e) == "" and "banco" in X.frase(e, motivos=True)
    viejo = X.base(_sana(Deposits=[{"end": "2015-12-31", "filed": "2016-02-20", "val": 5e9}]), "2025-12-31")
    assert not viejo.get("financiera")
    e = X.evaluar({"eps_12m": -1, "caja_12m": -.5, "crec_base": {"ventas_3a": .3}}, 100)
    assert e == {"motivo": "sin_ganancia"}
    assert X.evaluar({"eps_12m": 5}, 100) is None and X.frase(None) == ""  # guardado viejo, sin la base


def test_muestra_la_medida_que_menos_exige():
    f = {"eps_12m": 2.0, "caja_12m": 3.0, "crec_base": {"ventas_3a": .12, "ganancia_3a": .1}}
    e = X.evaluar(f, 100)
    assert e["con"] == "caja" and abs(e["exige"] - .234) < .001 and e["exigente"] is True
    t = X.frase(e, f)
    assert "crecer 23% por año" in t and "por ganancia pide 35%" in t and "ventas 12%, ganancia 10%" in t and "⚠️" in t
    assert X.evaluar({**f, "crec_base": {"ventas_3a": .30, "ganancia_3a": .1}}, 100)["exigente"] is False
    assert X.evaluar({**f, "crec_base": {"ventas_3a": .10, "ganancia_3a": 2.3}}, 100)["exigente"] is True  # rebote de un año malo
    assert X.evaluar(f, 60)["exigente"] is False       # pide poco: no se marca
    assert X.evaluar({**f, "crec_base": {}}, 100)["exigente"] is None
    assert "pico" in X.frase(e, {**f, "ciclica": True})
    meli = X.evaluar({"eps_12m": 37.0, "caja_12m": 241.0, "crec_base": {"ventas_3a": .26}}, 1517)
    assert meli["motivo"] == "dudosa" and "exige" not in meli and X.frase(meli) == "" and "29% por año" in X.frase(meli, motivos=True)
    assert "aunque la caja libre no crezca" in X.frase(X.evaluar(f, 20), f)


def test_desdoblamiento_lleva_la_caja():
    from mesa.agentes import fundamentos as fu
    f = {"eps_12m": 8.0, "caja_12m": 4.0, "pub": "2026-10-01"}
    assert fu.ajustar_desdoblamiento(f, [("2026-11-20", 4)]) and f["caja_12m"] == 1.0 and f["eps_12m"] == 2.0


def test_ficha_muestra_pero_no_vota_ni_llega_al_debate():
    from mesa.agentes import ficha_frio as ff, fundamentos as fu
    f = {"eps_12m": 2.0, "pe": 50.0}
    con = {**f, "exigido": X.evaluar({"eps_12m": 2, "caja_12m": 3, "crec_base": {"ventas_3a": .1, "ganancia_3a": .1}}, 100)}
    velas = [{"fecha": f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", "cierre": 100 + i * 0.1 + (i % 5) * 0.3, "maximo": 101 + i * 0.1,
              "minimo": 99 + i * 0.1, "volumen": 1000} for i in range(260)]
    plan = {"entrada": 126, "stop": 118, "objetivo": 135}
    a, b = (ff.ficha(velas, 126, plan, None, [], "cedears", fundamentos=x) for x in (f, con))
    assert {k: v for k, v in a.items() if k != "exigido"} == {k: v for k, v in b.items() if k != "exigido"}
    assert "🧮" in ff.texto(b) and "🧮" not in ff.texto(a)
    assert fu.frase(f) == fu.frase(con)


def test_cartera_lo_ve_pero_el_debate_no(monkeypatch, almacen):
    from mesa import cierre
    from mesa.agentes import balances, biblioteca, debate_cartera, fundamentos as fu
    visto = {}
    monkeypatch.setattr(balances, "actualizar", lambda *a, **k: {})
    monkeypatch.setattr(biblioteca, "actualizar", lambda *a, **k: {})
    monkeypatch.setattr(debate_cartera, "armar", lambda p, e, b, fund, ia: visto.update(fund) or {})
    f = {"eps_12m": 2.0, "pe": 50.0, "caja_12m": 3.0, "crec_base": {"ventas_3a": .1, "ganancia_3a": .1}}
    almacen.put(fu.CLAVE, {"KO": {**f, "exigido": X.evaluar(f, 100)}})
    ex = cierre._extras_manana(almacen, [{"ticker": "KO"}], {"precios": {"KO": {"grupo": "cedears"}}}, [], date(2026, 12, 24))
    assert "🧮" in ex["KO"]["exigido"] and "🧮" not in json.dumps(visto, ensure_ascii=False) and visto["KO"]
    from mesa.agentes import revision_manana as rm
    assert rm._papel("KO", "KO: mantener", 0, ex["KO"], "cartera")["exigido"].startswith("🧮")
