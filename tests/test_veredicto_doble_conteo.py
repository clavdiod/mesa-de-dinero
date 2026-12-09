"""09/12/2026: la revisión de la mañana dio VENDER con ok del supervisor a METR y NVDA por doble conteo."""
from mesa.agentes import veredicto_alarma as va
from mesa.agentes.mundo import NEGATIVO


def test_fine_de_looks_fine_no_es_multa():
    assert not NEGATIVO.search("Strip out Nvidia and struggling tech stocks, and the S&P 500 actually looks fine this quarter")
    assert NEGATIVO.search("Meta fined $1.3 billion by EU")
    assert NEGATIVO.search("EU fines Apple")
    assert NEGATIVO.search("Google faces record fine")


def test_un_analista_en_contra_y_el_debate_por_reglas_no_son_dos_motivos():
    # METR: un analista en contra y el debate por reglas (mismas señales) "pesa lo bajista"
    est = {"opinion_cartera": {"METR": {"a_favor": [], "en_contra": ["Fuerza relativa"]}}}
    deb = {"alcista": "-", "bajista": "-", "pesa": "bajista", "fuente": "reglas"}
    v = va.diario("METR", {"ticker": "METR", "precio": 1668}, 1924, est, {}, deb)
    assert not v["ok"] and v["veredicto"] != "salir"
    assert "en el debate pesa lo bajista" not in v["motivos_salir"]
    # el debate con IA sí es una opinión aparte
    v2 = va.diario("METR", {"ticker": "METR", "precio": 1668}, 1924, est, {}, {**deb, "fuente": "ia"})
    assert "en el debate pesa lo bajista" in v2["motivos_salir"]


def test_la_noticia_no_cuenta_tambien_como_agente_en_contra():
    est = {"opinion_cartera": {"NVDA": {"a_favor": ["Técnico"], "en_contra": ["Corresponsal", "Volumen"]}},
           "senales": [{"agente": "mundo", "ticker": "NVDA", "direccion": -1, "fuerza": 0.4, "texto": "Noticias de Nvidia: x"}]}
    v = va.diario("NVDA", {"ticker": "NVDA", "precio": 10780}, 9660, est, {}, None)
    assert "más agentes en contra" not in v["motivos_salir"]          # 1 a 1 sin el Corresponsal
    assert "noticia de la empresa en contra" in v["motivos_salir"]
    assert not v["ok"]


def test_10q_atrasado_y_debilidad_material_son_malas():
    assert NEGATIVO.search("Nvidia delays its 10-Q and reports material weaknesses in its financial controls")
    assert NEGATIVO.search("Nvidia Files Late-Filing Notice for 10-Q")


def test_mantener_decidido_no_vuelve_a_pedir_salir():
    est = {"opinion_cartera": {"NVDA": {"a_favor": [], "en_contra": ["Técnico", "Volumen", "Fuerza relativa"]}}}
    c = {"ticker": "NVDA", "precio": 10780, "mantener_decidido": "2026-12-09"}
    v = va.diario("NVDA", c, 9660, est, {}, {"pesa": "bajista", "fuente": "ia", "alcista": "-", "bajista": "-"})
    assert v["veredicto"] == "mantener" and not v["ok"] and "09/12" in v["linea"]
    grave = {**est, "senales": [{"agente": "hechos_emisor", "ticker": "NVDA", "direccion": -1, "fuerza": 0.6, "texto": "x"}]}
    assert va.diario("NVDA", c, 9660, grave, {}, None)["veredicto"] == "atento"
