from datetime import date, timedelta

import numpy as np

from mesa.agentes import colas
from mesa.agentes import termometro_opciones as TO

HOY = date(2026, 12, 17)


def _op(tipo, k, iv, delta, vol=10, dias=30, bid=100, ask=102):
    return {"simbolo": f"{tipo}{k}", "tipo": tipo, "strike": k, "vence": "2027-01-16", "dias": dias, "bid": bid, "ask": ask,
            "spread_pct": round((ask - bid) / ((ask + bid) / 2) * 100, 1) if bid and ask else None, "operaciones": 5, "volumen": vol, "iv": iv, "delta": delta}


def _cadena(iv_atm=0.50, iv_put=0.60, iv_call=0.45, vol_p=100, vol_c=100):
    return [_op("C", 6000, iv_atm, 0.52, vol_c // 2), _op("P", 6000, iv_atm, -0.48, vol_p // 2),
            _op("C", 6600, iv_call, 0.25, vol_c // 2), _op("P", 5400, iv_put, -0.25, vol_p // 2),
            _op("C", 6100, 0.99, 0.45, 0, bid=None, ask=None),  # sin puntas: no cuenta para la IV
            _op("C", 6050, 0.99, 0.50, 0, dias=5)]               # vence en 5 días: no cuenta


def _historia(n, iv=0.40, pc=1.0, sg=8.0, tk="GGAL"):
    return [{"fecha": (HOY - timedelta(days=i + 1)).isoformat(), "ticker": tk, "iv": iv + (i % 10) / 100, "put_call": pc, "sesgo": sg}
            for i in range(n)]


def test_iv_cerca_usa_solo_liquidas_y_cerca_del_precio():
    assert TO.iv_cerca(_cadena(iv_atm=0.5), 6000) == 0.5


def test_sesgo_y_put_call():
    cad = _cadena(iv_put=0.60, iv_call=0.45, vol_p=300, vol_c=100)
    assert TO.sesgo(cad) == 15.0
    assert TO.put_call(cad)["ratio"] == 3.0


def test_sin_historia_no_dice_alto_ni_bajo():
    r = TO.leer("GGAL", 6000, _cadena(), _historia(5), HOY)
    assert r["percentil_iv"] is None and r["nivel"] is None and "juntando historia" in r["termometro"]


def test_iv_alta_contra_su_historia():
    r = TO.leer("GGAL", 6000, _cadena(iv_atm=0.80), _historia(60), HOY)
    assert r["nivel"] == "alto" and r["percentil_iv"] == 100


def test_miedo_necesita_las_dos_senales():
    h = _historia(60, pc=1.0, sg=5.0)
    ambas = TO.leer("GGAL", 6000, _cadena(iv_put=0.70, iv_call=0.45, vol_p=300, vol_c=100), h, HOY)
    solo_pc = TO.leer("GGAL", 6000, _cadena(iv_put=0.48, iv_call=0.45, vol_p=300, vol_c=100), h, HOY)
    assert ambas["miedo"] is True and "MIEDO" in ambas["lectura_miedo"]
    assert solo_pc["miedo"] is False


def test_hoy_no_se_compara_contra_si_mismo():
    h = _historia(30) + [{"fecha": HOY.isoformat(), "ticker": "GGAL", "iv": 9.9, "put_call": 1, "sesgo": 1}]
    r = TO.leer("GGAL", 6000, _cadena(iv_atm=0.80), h, HOY)
    assert r["percentil_iv"] == 100 and r["dias_guardados"] == 30


def test_registrar_un_valor_por_dia_y_tope():
    t1 = TO.termometro({"GGAL": (6000, _cadena(iv_atm=0.5))}, [], HOY)
    t2 = TO.termometro({"GGAL": (6000, _cadena(iv_atm=0.6))}, [], HOY)
    h = TO.registrar(TO.registrar([], t1), t2)
    assert len(h) == 1 and h[0]["iv"] == 0.6
    h = TO.registrar(_historia(TO.HIST_MAX + 30), t2)
    assert len(h) == TO.HIST_MAX and h[-1]["fecha"] == HOY.isoformat()


def test_termometro_pasa_ivs_y_ggal_primero():
    t = TO.termometro({"YPFD": (6000, _cadena(iv_atm=0.4)), "GGAL": (6000, _cadena(iv_atm=0.5))}, [], HOY)
    assert t["papeles"][0]["ticker"] == "GGAL" and t["ivs"] == {"GGAL": 0.5, "YPFD": 0.4} and t["modo"] == "sombra"


def test_colas_sin_iv_igual_que_antes_y_con_iv_alta_mas_riesgo():
    rng = np.random.default_rng(5)
    c = list(100 * np.exp(np.cumsum(np.r_[0, rng.normal(0, 0.012, 300)])))
    base = colas.analizar("X", c, 3000)
    otra = colas.analizar("X", c, 3000, iv=None)
    assert base == otra and "con_iv" not in base
    con = colas.analizar("X", c, 3000, iv=0.80)
    assert {k: con[k] for k in base} == base  # lo de siempre no cambia
    assert con["con_iv"]["p_toca_menos8_20r"] > base["p_toca_menos8_20r"]


# ---------- 17/12: los analistas lo usan ----------

def _term(nivel_ggal=None, miedo=False, papel=None):
    ps = [{"ticker": "GGAL", "iv": 0.6, "nivel": nivel_ggal, "percentil_iv": 90 if nivel_ggal == "alto" else 50, "miedo": miedo}]
    if papel:
        ps.append({"ticker": papel[0], "iv": 0.7, "nivel": papel[1], "percentil_iv": 95, "miedo": False})
    return {"fecha": HOY.isoformat(), "papeles": ps, "ivs": {p["ticker"]: p["iv"] for p in ps}}


def test_cargar_ignora_otro_dia():
    TO.cargar({**_term("alto"), "fecha": "2026-12-16"}, HOY)
    assert TO.HOY == {} and TO.iv_de("GGAL") is None and TO.para_riesgo("YPFD") == {"reducir": False, "avisos": []}


def test_riesgo_reduce_con_iv_alta_y_miedo_solo_avisa():
    TO.cargar(_term("normal", miedo=True), HOY)
    r = TO.para_riesgo("PAMP")
    assert r["reducir"] is False and any("miedo" in a for a in r["avisos"])
    TO.cargar(_term("alto"), HOY)
    assert TO.para_riesgo("PAMP")["reducir"] is True
    TO.cargar(_term("normal", papel=("YPFD", "alto")), HOY)
    assert TO.para_riesgo("YPFD")["reducir"] is True and TO.para_riesgo("PAMP")["reducir"] is False
    assert TO.iv_de("YPFDD") == 0.7  # especie en dólares usa la IV del papel
    assert "IV 60%" in TO.texto_corto()
    TO.cargar(None, HOY)


def test_ficha_de_colas_toma_lo_mas_prudente():
    rng = np.random.default_rng(6)
    c = list(100 * np.exp(np.cumsum(np.r_[0, rng.normal(0, 0.012, 300)])))
    base = colas.para_ficha(c, c[-1], c[-1] * 0.93, c[-1] * 1.12)
    con = colas.para_ficha(c, c[-1], c[-1] * 0.93, c[-1] * 1.12, iv=0.9)
    assert con["p_toca_stop"] > base["p_toca_stop"] and con["p_toca_stop_historico"] == base["p_toca_stop"]
    assert con["tamano_max_pct"] <= base["tamano_max_pct"] and con["p_llega_obj"] == base["p_llega_obj"]
    assert "esperan las opciones" in colas.texto_ficha(con)
    assert colas.para_ficha(c, c[-1], c[-1] * 0.93, c[-1] * 1.12, iv=0.01) == base  # IV más baja que el histórico: no cambia
