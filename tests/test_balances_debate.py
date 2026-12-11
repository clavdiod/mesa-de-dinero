from datetime import date

from mesa.agentes import balances as bl
from mesa.agentes import debate_cartera as dc
from mesa.agentes import revision_manana as rm

HOY = date(2026, 12, 1)

SORPRESAS = {"data": {"earningsSurpriseTable": {"rows": [
    {"fiscalQtrEnd": "Oct 2026", "dateReported": "11/19/2026", "eps": 1.30, "consensusForecast": "1.20", "percentageSurprise": "8.33"},
    {"fiscalQtrEnd": "Jul 2026", "dateReported": "8/27/2026", "eps": 1.05, "consensusForecast": "1.01", "percentageSurprise": "3.96"},
    {"fiscalQtrEnd": "Apr 2026", "dateReported": "5/28/2026", "eps": 0.96, "consensusForecast": "0.93", "percentageSurprise": "3.23"},
    {"fiscalQtrEnd": "Jan 2026", "dateReported": "2/25/2026", "eps": 0.89, "consensusForecast": "0.85", "percentageSurprise": "4.71"},
]}}}


def _ts(tipo, pares):
    return {"meta": {"type": [tipo]}, tipo: [{"asOfDate": f, "reportedValue": {"raw": v}} for f, v in pares]}


YAHOO = {"timeseries": {"result": [
    _ts("quarterlyTotalRevenue", [("2025-10-31", 100.0), ("2026-04-30", 120.0), ("2026-07-31", 130.0), ("2026-10-31", 150.0)]),
    _ts("quarterlyNetIncome", [("2025-10-31", 20.0), ("2026-04-30", 25.0), ("2026-07-31", 28.0), ("2026-10-31", 36.0)]),
    {"meta": {"type": ["quarterlyGrossProfit"]}},
]}}


def test_simbolo_adr_y_cedear():
    assert bl.simbolo("YPFD") == "YPF" and bl.simbolo("PAMP") == "PAM" and bl.simbolo("NVDA") == "NVDA"


def test_lee_fuentes():
    s = bl.leer_sorpresas(SORPRESAS)
    assert s[0]["fecha"] == "2026-11-19" and s[0]["esperado"] == 1.2 and s[0]["sorpresa_pct"] == 8.3
    t = bl.leer_yahoo(YAHOO)
    assert [x["fin"] for x in t][-1] == "2026-10-31" and t[-1]["neta"] == 36.0
    n = bl.leer_nasdaq_financials({"data": {"incomeStatementTable": {
        "headers": {"value1": "Period Ending:", "value2": "10/31/2026", "value3": "7/31/2026"},
        "rows": [{"value1": "Total Revenue", "value2": "$150,000", "value3": "$130,000"},
                 {"value1": "Net Income", "value2": "($5,000)", "value3": "$28,000"}]}}})
    assert n[-1] == {"fin": "2026-10-31", "ventas": 150_000_000, "neta": -5_000_000}


def test_balance_bueno_contra_anio_anterior():
    r = bl.analizar({"sorpresas": bl.leer_sorpresas(SORPRESAS), "trimestres": bl.leer_yahoo(YAHOO)}, HOY)
    assert r["veredicto"] == "bueno" and r["contra"] == "anual" and r["ventas_pct"] == 50.0
    assert "contra 1,20 que esperaban" in r["frase"] and "últimos 4 balances" in r["frase"] and "mismo trimestre del año pasado" in r["frase"]
    assert not r["nuevo"]


def test_balance_flojo_recien_presentado():
    d = {"sorpresas": [{"trimestre": "Sep 2026", "fecha": "2026-11-28", "eps": 0.5, "esperado": 0.8, "sorpresa_pct": -37.5}],
         "trimestres": [{"fin": "2026-06-30", "ventas": 100.0, "neta": 10.0}, {"fin": "2026-09-30", "ventas": 90.0, "neta": -2.0}]}
    r = bl.analizar(d, HOY)
    assert r["veredicto"] == "malo" and r["nuevo"] and "pasó de ganancia a pérdida" in r["frase"] and "trimestre anterior" in r["frase"]


def test_sin_datos():
    assert bl.analizar({"sorpresas": [], "trimestres": []}, HOY)["veredicto"] == "sin_datos"


def test_actualizar_usa_cache_y_no_repite(almacen, monkeypatch):
    llamadas = []
    monkeypatch.setattr(bl, "bajar", lambda s: llamadas.append(s) or {"sorpresas": bl.leer_sorpresas(SORPRESAS), "trimestres": []})
    r = bl.actualizar(almacen, ["NVDA", "YPFD", "SPY"], HOY)
    assert set(llamadas) == {"NVDA", "YPF"} and r["YPFD"]["simbolo"] == "YPF"
    bl.actualizar(almacen, ["NVDA"], HOY)
    assert len(llamadas) == 2  # ya se bajó hoy


def _estado():
    return {"precios": {"NVDA": {"ultimo": 11500, "grupo": "cedears"}}, "senales": [
        {"agente": "tecnico", "ticker": "NVDA", "direccion": 1, "fuerza": 0.6, "texto": "Arriba de su media de 20."},
        {"agente": "wallstreet", "ticker": "NVDA", "direccion": 1, "fuerza": 0.5, "texto": "Momentum de 12 meses fuerte."},
        {"agente": "mundo", "ticker": "NVDA", "direccion": -1, "fuerza": 0.3, "texto": "Restricciones a chips en China."}]}


def test_debate_por_reglas():
    d = dc.armar([("NVDA", {"ticker": "NVDA", "precio": 10780})], _estado(), {"NVDA": {"veredicto": "bueno", "frase": "Último balance: bueno."}})
    x = d["NVDA"]
    assert x["pesa"] == "alcista" and x["fuente"] == "reglas" and "Técnico" in x["alcista"] and "China" in x["bajista"]
    assert "🐂" in dc.linea(x) and "pesa más lo alcista" in dc.linea(x)


class _IA:
    disponible = True

    def __init__(self):
        self.msgs = []

    def json(self, sistema, mensaje, rapido=True, max_tokens=None):
        self.msgs.append((sistema, mensaje))
        return {"alcista": "Viene fuerte.", "bajista": "China.", "pesa": "parejo", "por_que": "Se compensan."}


def test_debate_con_ia_lleva_las_reglas_de_clau():
    ia = _IA()
    d = dc.armar([("NVDA", None)], _estado(), {}, {}, ia)
    assert d["NVDA"]["fuente"] == "ia" and d["NVDA"]["pesa"] == "parejo"
    assert "asegurar ganancia" in ia.msgs[0][0] and "Momentum" in ia.msgs[0][1]


def _pos(tk, compra, alarma=None, vence=None, largo=False):
    c = {"ticker": tk, "precio": compra, "alertas": [{"tipo": "baja", "nivel": alarma}] if alarma else []}
    if vence:
        c["vence"] = vence
    if largo:
        c["largo_plazo"] = True
    return c


def test_revision_muestra_debate_y_balance_sin_cambiar_la_accion():
    ex = {"NVDA": {"debate": {"alcista": "a", "bajista": "b", "pesa": "bajista", "por_que": "x", "fuente": "reglas"},
                   "balance": {"veredicto": "bueno", "fecha": "2026-11-19", "nuevo": False, "frase": "Último balance: bueno."}}}
    inf = rm.armar([_pos("NVDA", 10780, 9000)], _estado(), HOY, extras=ex)
    l = inf["lineas"][0]
    assert "MANTENER" in l and "VENDER" not in l and "📊 balance bueno (19/11)" in l and "⚖️ pesa lo bajista" in l
    p = inf["papeles"][0]
    assert p["debate"]["pesa"] == "bajista" and p["balance"] == "Último balance: bueno." and p["de"] == "cartera"


def test_balance_flojo_nuevo_pide_revisar_pero_no_vender():
    ex = {"NVDA": {"balance": {"veredicto": "malo", "fecha": "2026-11-28", "nuevo": True, "frase": "f"}}}
    est = {**_estado(), "senales": []}
    inf = rm.armar([_pos("NVDA", 10780, 9000)], est, HOY, extras=ex)
    assert "REVISAR: presentó un balance flojo" in inf["lineas"][0] and "VENDER" not in inf["lineas"][0]
    # 03/12: balance flojo y China en contra, pero técnico y Wall Street a favor: el supervisor no da el ok para vender
    inf = rm.armar([_pos("NVDA", 10780, 9000)], _estado(), HOY, extras=ex)
    assert "VENDER" not in inf["lineas"][0]
    # largo plazo (como YPFD): solo atento
    est = {"precios": {"YPFD": {"ultimo": 60000, "grupo": "acciones"}}}
    inf = rm.armar([_pos("YPFD", 55000, 40000, largo=True)], est, HOY, extras={"YPFD": ex["NVDA"]})
    assert "ATENTO: presentó un balance flojo (largo plazo" in inf["lineas"][0]


def test_fin_de_plazo_con_debate_alcista_sugiere_estirar():
    ex = {"NVDA": {"debate": {"alcista": "a", "bajista": "b", "pesa": "alcista", "por_que": "", "fuente": "reglas"}}}
    inf = rm.armar([_pos("NVDA", 10780, 9000, "2026-12-01")], _estado(), HOY, extras=ex)
    assert "conviene estirarlo" in inf["lineas"][0]


def test_lista_lleva_debate_y_balance():
    ex = {"VIST": {"debate": {"alcista": "a", "bajista": "b", "pesa": "alcista", "por_que": "", "fuente": "reglas"},
                   "balance": {"veredicto": "mixto", "frase": "f"}}}
    est = {**_estado(), "precios": {"NVDA": {"ultimo": 11500, "grupo": "cedears"}, "VIST": {"ultimo": 30000}}}
    inf = rm.armar([_pos("NVDA", 10780)], est, HOY, lista=[{"ticker": "VIST"}], extras=ex)
    assert "📊 balance mixto" in inf["lineas"][-1] and "⚖️ pesa lo alcista" in inf["lineas"][-1]
    assert [p["ticker"] for p in inf["papeles"]] == ["NVDA", "VIST"] and inf["papeles"][1]["de"] == "lista"
