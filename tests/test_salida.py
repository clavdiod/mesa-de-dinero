from mesa.agentes import salida


def _velas(sube=True):
    return [{"fecha": f"d{i:03d}", "cierre": 100 + (i * 0.5 if sube else -i * 0.3) + (i % 3), "volumen": 1000} for i in range(220)]


def test_nunca_vuelve_a_perdida_y_decide():
    v = _velas(True)
    p = v[-1]["cierre"] * 1.01
    r = salida.analizar("CEPU", p, compra=p / 1.04, salida=p / 1.005, velas=v, titulo={"volumen": 3000, "maximo": p, "minimo": p * 0.97, "variacion": 2},
                        grupo="acciones", a_favor=["a", "b"], en_contra=[], hora="15:00")
    assert r["accion"] == "dejar_correr" and r["alarma"] >= (p / 1.04) * 1.015
    vb = _velas(False); pb = vb[-1]["cierre"] * 0.99
    r2 = salida.analizar("CEPU", pb, compra=pb / 1.04, salida=pb / 1.005, velas=vb, titulo={"volumen": 3000, "maximo": pb * 1.04, "minimo": pb * 0.995, "variacion": -2},
                         grupo="acciones", a_favor=[], en_contra=["a", "b"], hora="15:00")
    assert r2["accion"] == "vender_todo"


def test_el_macd_informa_pero_no_cuenta(monkeypatch):
    """01/01/2027: el MACD se muestra como dato; el puntaje y las listas son iguales con positivo o negativo."""
    from mesa.agentes import ficha_frio
    v = [{"fecha": f"d{i}", "cierre": 100 + i % 7, "maximo": 108, "minimo": 99, "volumen": 1000} for i in range(150)]
    def con(m):
        monkeypatch.setattr(ficha_frio, "lecturas", lambda c, g: {"macd": m, "rsi": 50})
        return salida.analizar("X", 104, 90, 104, v, {"volumen": 1000, "maximo": 105, "minimo": 103, "variacion": 0}, "cedears")
    a, b = con("positivo"), con("negativo")
    assert a["informa"] == ["MACD positivo"] and b["informa"] == ["MACD negativo"]
    assert (a["puntaje"], a["a_favor"], a["en_contra"], a["accion"]) == (b["puntaje"], b["a_favor"], b["en_contra"], b["accion"])
    assert not any("MACD" in x for x in a["a_favor"] + b["en_contra"])


def test_el_macd_negativo_sigue_frenando_compras_argentinas():
    from mesa.agentes import ficha_frio
    c = [100 + i * 0.5 for i in range(200)] + [200 - i * 2 for i in range(20)]
    assert any("MACD negativo" in x for x in ficha_frio.lecturas(c, "acciones")["malas"])
    assert not any("MACD" in x for x in ficha_frio.lecturas(c, "cedears")["malas"])


def test_el_aviso_muestra_el_dato_aparte():
    from mesa.agentes.seguimiento_cartera import _informa
    assert _informa({"informa": ["MACD negativo"]}) == " Solo como dato: MACD negativo." and _informa({"a_favor": []}) == _informa(None) == ""
