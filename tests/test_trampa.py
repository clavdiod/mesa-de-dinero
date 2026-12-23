from mesa.agentes import trampa as T


def _a(anio, v, etiqueta=None):
    return {"start": f"{anio}-01-01", "end": f"{anio}-12-31", "filed": f"{anio + 1}-02-20", "val": v}


def _facts(gan, ven, op=None):
    f = lambda xs: {"units": {"USD": xs}}
    g = {"NetIncomeLoss": f(gan), "Revenues": f(ven)}
    if op: g["OperatingIncomeLoss"] = f(op)
    return {"facts": {"us-gaap": g}}


def test_doce_meses_sin_cuarto_trimestre():
    xs = [_a(2024, 100), _a(2025, 120), {"start": "2025-01-01", "end": "2025-06-30", "filed": "2025-08-01", "val": 50},
          {"start": "2026-01-01", "end": "2026-06-30", "filed": "2026-08-01", "val": 90},
          {"start": "2026-04-01", "end": "2026-06-30", "filed": "2026-08-01", "val": 48}]  # el trimestre suelto no confunde
    assert T.doce_meses(xs)["2026-06-30"] == 120 + 90 - 50
    assert "2026-06-30" not in T.doce_meses(xs, "2026-07-31")  # no mira el futuro


def test_salto_tipo_moderna():
    j = _facts([_a(2017, -256), _a(2018, -385), _a(2019, -514), _a(2020, -747), _a(2021, 12202)], [_a(2020, 803), _a(2021, 18471)], [_a(2021, 13296)])
    e = T.evaluar(j)
    assert e["senales"] == ["salto"] and e["ventas_baja"] is False


def test_empresa_estable_limpia_y_unica_vez():
    gan = [_a(y, 100 + y - 2020) for y in range(2021, 2026)]
    ven = [_a(y, 1000 + 50 * (y - 2020)) for y in range(2021, 2026)]
    assert T.evaluar(_facts(gan, ven, [_a(2025, 140)]))["senales"] == []
    assert T.evaluar(_facts(gan, ven, [_a(2025, 60)]))["senales"] == ["unica_vez"]
    assert T.evaluar(_facts(gan, ven))["unica_vez"] is None  # sin dato no acusa
    assert T.evaluar(_facts(gan, ven[:-1] + [_a(2025, 900)]))["senales"] == ["ventas_baja"]


def test_ficha_muestra_pero_no_vota():
    from mesa.agentes import ficha_frio as ff, fundamentos as fu
    f = {"eps_12m": 6.0, "pe": 9.0}
    con_t = {**f, "trampa": {"senales": ["salto", "ventas_baja"], "veces": 4.8, "ventas_pct": -3.2}}
    velas = [{"fecha": f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", "cierre": 100 + i * 0.1 + (i % 5) * 0.3, "maximo": 101 + i * 0.1,
              "minimo": 99 + i * 0.1, "volumen": 1000} for i in range(260)]
    plan = {"entrada": 126, "stop": 118, "objetivo": 135}
    a, b = (ff.ficha(velas, 126, plan, None, [], "cedears", fundamentos=x) for x in (f, con_t))
    assert {k: v for k, v in a.items() if k != "trampa"} == {k: v for k, v in b.items() if k != "trampa"}  # nada más cambia
    assert "4,8 veces" in ff.texto(b) and "bajaron 3,2%" in ff.texto(b) and "trampa" not in ff.texto(a)
    assert fu.frase(f) == fu.frase(con_t)  # tampoco llega al debate
    assert T.frase(None) == T.frase({"senales": []}) == ""
