from datetime import date

from mesa.agentes import afuera as A, fundamentos as fu, posiciones as po

HOY = date(2026, 12, 23)


def _x(anio, v, pub, form="20-F"):
    return {"start": f"{anio}-01-01", "end": f"{anio}-12-31", "filed": pub, "val": v, "form": form}


def _j(gan, ven=None, tax="ifrs-full"):
    k = ("ProfitLossAttributableToOwnersOfParent", "Revenue") if tax == "ifrs-full" else ("NetIncomeLoss", "Revenues")
    return {"facts": {tax: {k[0]: {"units": gan}, **({k[1]: {"units": ven}} if ven else {})}}}


def test_compara_dentro_del_mismo_balance_y_elige_la_moneda_con_dos_anios():
    gan = {"TWD": [_x(2024, 100, "2025-04-10"), _x(2024, 110, "2026-04-10"), _x(2025, 220, "2026-04-10")],  # 2024 se corrigió de 100 a 110
           "USD": [_x(2025, 7, "2026-04-10")]}  # traducción a dólares, un solo año
    e = A.evaluar(_j(gan, {"TWD": [_x(2024, 1000, "2026-04-10"), _x(2025, 1100, "2026-04-10")]}), HOY)
    assert (e["moneda"], e["ganancia"], e["ganancia_antes"], e["ventas_pct"]) == ("TWD", 220, 110, 10.0)
    t = A.frase(e, HOY)
    assert "+100%" in t and "ventas +10,0%" in t and "31/12/2025" in t and "viejo" not in t


def test_viejo_avisa_y_muy_viejo_no_se_usa():
    e = A.evaluar(_j({"USD": [_x(2024, 5e8, "2025-04-10")]}), HOY)
    assert "dato viejo" in A.frase(e, HOY) and "500 millones de dólares" in A.frase(e, HOY)
    assert A.evaluar(_j({"USD": [_x(2023, 5e8, "2024-04-10")]}), HOY) is None


def test_perdidas_en_palabras():
    f = lambda g, a: A.frase({"al": "2025-12-31", "moneda": "USD", "ganancia": g, "ganancia_antes": a}, HOY)
    assert "perdió 826 millones" in f(-826e6, 2e9) and "había ganado" in f(-826e6, 2e9)
    assert "había perdido" in f(1e8, -1e8) and "perdió 200 millones" in f(-1e8, -2e8)


def test_empresa_de_eeuu_no_entra():
    assert A.evaluar(_j({"USD": [_x(2024, 1, "2025-02-01", "10-K"), _x(2025, 2, "2026-02-01", "10-K")]}, tax="us-gaap"), HOY) is None


def test_no_activa_el_freno_de_perdida():
    f = {"afuera": {"al": "2025-12-31", "moneda": "CNY", "ganancia": -1.5e10, "ganancia_antes": -2e10}}
    assert po.frenos_perdida("panico", "cedears", f) == []
    assert "perdió" in fu.frase(f)


class _R:
    def __init__(self, j): self.j = j
    def json(self): return self.j


def test_numero_anterior_suma_la_historia(monkeypatch):
    d = lambda v, pub: {"facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": [_x(v, v, pub, "10-K")]}}}}}
    monkeypatch.setattr(fu._S, "get", lambda u, **k: _R(d(2025, "2026-02-01") if "0000034088" in u else d(2026, "2027-02-01")))
    xs = fu.hechos("0002115436")["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
    assert [x["val"] for x in xs] == [2025, 2026]
    assert len(fu.hechos("0000000001")["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]) == 1  # las demás, igual que siempre


class _Al(dict):
    def put(self, k, v): self[k] = v


def _prep(monkeypatch, base, ciks=lambda: {"XOM": "1", "ZZZ": "2"}):
    monkeypatch.setattr(fu, "_ciks", ciks)
    monkeypatch.setattr(fu, "base_sec", base)
    monkeypatch.setattr(fu, "yahoo_varios", lambda ts: {})


def test_si_se_pierden_los_balances_se_ve(monkeypatch):
    _prep(monkeypatch, lambda c: None)
    a = _Al({fu.CLAVE: {"XOM": {"eps_12m": 6.0, "pub": "2026-02-01", "sec_fecha": "2026-01-01"}}})
    t = fu.actualizar(a, ["XOM", "ZZZ"], HOY)
    assert t["XOM"]["se_perdio"] == "2026-12-23" and "dejó de encontrar" in fu.frase(t["XOM"])
    assert "se_perdio" not in t["ZZZ"]  # la que nunca tuvo no avisa
    assert po.frenos_perdida("panico", "cedears", t["XOM"]) == []
    t = fu.actualizar(a, ["XOM"], date(2027, 1, 5))
    assert t["XOM"]["se_perdio"] == "2026-12-23"  # sigue avisando


def test_sin_listado_de_la_sec_no_borra_nada(monkeypatch):
    def falla(): raise OSError("caída")
    _prep(monkeypatch, lambda c: None, falla)
    guardado = {"eps_12m": 6.0, "pub": "2026-02-01", "sec_fecha": "2026-01-01"}
    a = _Al({fu.CLAVE: {"XOM": dict(guardado)}})
    assert fu.actualizar(a, ["XOM"], HOY)["XOM"] == guardado
