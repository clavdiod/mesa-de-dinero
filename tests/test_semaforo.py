from datetime import datetime

import pytest

from mesa.agentes import semaforo as sf
from mesa.nucleo.reloj import TZ


def _ts(txt):
    return int(datetime.fromisoformat(txt).replace(tzinfo=sf.NY).timestamp())


def _res(velas, regular=None):
    r = {"timestamp": [_ts(t) for t, *_ in velas],
         "indicators": {"quote": [{"open": [v[1] for v in velas], "close": [v[2] for v in velas]}]}, "meta": {}}
    if regular:
        r["meta"]["tradingPeriods"] = {"regular": [[{"start": _ts(a), "end": _ts(b)}] for a, b in regular]}
    return r


# 21/12 cierra 90; 22/12 cierra 100; después de hora 103; 23/12 pre-market 97
BASE = [("2026-12-21T15:30", 90, 90), ("2026-12-22T09:30", 95, 96), ("2026-12-22T15:30", 99, 100), ("2026-12-22T17:00", 103, 103),
        ("2026-12-23T05:00", 98, 97), ("2026-12-23T09:30", 98, 99), ("2026-12-23T15:30", 101, 102)]
MAÑANA = datetime(2026, 12, 23, 8, 15, tzinfo=TZ)
PRECIOS = {"MU": {"grupo": "cedears"}, "MUD": {"grupo": "cedears"}, "DISN": {"grupo": "cedears"}, "YPFD": {"grupo": "acciones"},
           "KO": {"grupo": "cedears"}, "ALUA": {"grupo": "acciones"}, "AL30": {"grupo": "soberanos"}}


@pytest.fixture(autouse=True)
def _todos_confiables(request, monkeypatch):
    if "filtro" not in request.node.name:
        monkeypatch.setattr(sf, "confiable", lambda f, u: True)


def _cart(*tks):
    return [{"ticker": t} for t in tks]


def test_compara_con_el_cierre_regular_de_ayer_y_no_mira_el_futuro():
    m = sf.medir(*sf.leer_velas(_res(BASE)), MAÑANA)
    assert m["ref"] == 100 and m["ref_fecha"] == "2026-12-22" and m["var"] == -3.0


def test_sin_operaciones_de_hoy_no_hay_dato():
    assert sf.medir(*sf.leer_velas(_res(BASE[:4])), MAÑANA) is None


def test_referencia_vieja_o_salto_absurdo_no_es_dato():
    assert sf.medir(*sf.leer_velas(_res([("2026-12-10T15:30", 100, 100), BASE[4]])), MAÑANA) is None
    assert sf.medir(*sf.leer_velas(_res([("2026-12-22T15:30", 1000, 1000), BASE[4]])), MAÑANA) is None


def test_media_rueda_usa_el_horario_del_dia():
    velas = [("2026-12-24T12:30", 100, 100), ("2026-12-24T14:00", 110, 110), ("2026-12-28T05:00", 101, 101)]
    r = _res(velas, [("2026-12-24T09:30", "2026-12-24T13:00")])
    m = sf.medir(*sf.leer_velas(r), datetime(2026, 12, 28, 8, 15, tzinfo=TZ))
    assert m["ref"] == 100 and m["var"] == 1.0


def test_simbolos_traduce_y_solo_toma_cedears():
    assert sf.simbolos(_cart("MU", "MUD", "DISN", "YPFD", "ALUA", "AL30"), PRECIOS) == {"MU": "MU", "MUD": "MU", "DISN": "DIS"}
    assert sf.armar(_cart("ALUA", "AL30", "YPFD"), PRECIOS, MAÑANA, lambda s: None) is None


def test_linea_con_colores_y_sin_dato():
    s = sf.armar(_cart("MU", "DISN", "KO"), PRECIOS, MAÑANA, lambda x: {"MU": _res(BASE), "DIS": _res(BASE[:4] + [("2026-12-23T05:00", 100, 100.5)])}.get(x))
    assert "🔴 MU -3,0%" in s["linea"] and "🟡 el resto" in s["linea"] and "Sin dato: KO" in s["linea"] and "0,0%" not in s["linea"]


def test_todo_caido_dice_sin_dato():
    s = sf.armar(_cart("MU"), PRECIOS, MAÑANA, lambda x: None)
    assert "sin dato" in s["linea"] and not s["papeles"]


INF = {"lineas": ["• MU: MANTENER."], "texto": "Nada que hacer.", "corto": "Nada que hacer.", "atencion": 0, "urgente": False}


class _Alm(dict):
    def put(self, k, v):
        self[k] = v


def _correr(monkeypatch, modo, bajar=lambda s: _res(BASE)):
    monkeypatch.setattr(sf, "modo", lambda: modo)
    original = sf.armar
    monkeypatch.setattr(sf, "armar", lambda c, p, t: original(c, p, t, bajar))
    monkeypatch.setattr(sf, "completar", lambda r, h: r)
    a = _Alm()
    return a, sf.correr(a, _cart("MU"), {"precios": PRECIOS}, MAÑANA, dict(INF))


def test_sombra_anota_y_no_cambia_nada(monkeypatch):
    a, inf = _correr(monkeypatch, "sombra")
    assert inf == INF and a[sf.CLAVE][0]["papeles"]["MU"]["var"] == -3.0


def test_visible_solo_agrega_el_renglon(monkeypatch):
    _, inf = _correr(monkeypatch, "visible")
    assert inf["lineas"][0].startswith("🌙") and inf["lineas"][1:] == INF["lineas"]
    assert all(inf[k] == INF[k] for k in ("corto", "atencion", "urgente"))


def test_apagado_o_con_error_deja_el_informe_igual(monkeypatch):
    a, inf = _correr(monkeypatch, "apagado")
    assert inf == INF and not a
    monkeypatch.setattr(sf, "modo", lambda: "visible")
    monkeypatch.setattr(sf, "armar", lambda *x: 1 / 0)
    assert sf.correr(a, _cart("MU"), {}, MAÑANA, dict(INF)) == INF


def test_completa_con_lo_que_paso_despues_y_resume():
    s = sf.armar(_cart("MU"), PRECIOS, MAÑANA, lambda x: _res(BASE))
    reg = sf.completar(sf.anotar(sf.anotar([], s), s), "2026-12-24", lambda x: _res(BASE))
    x = reg[0]["papeles"]["MU"]
    assert len(reg) == 1 and x["apertura"] == -2.0 and x["cierre"] == 2.0
    r = sf.resumen([{"fecha": "2026-12-23", **x}], 1.5)
    assert r["apertura_igual"] == 100 and r["cierre_igual"] == 0 and r["parte_mediana"] == 67 and r["despues_de_abrir"] < 0


def test_en_la_config_arranca_en_sombra():
    assert sf.modo() == "sombra"


def _dias(n, var, apertura):
    return [{"fecha": f"2026-{1 + k // 28:02d}-{1 + k % 28:02d}", "var": var, "apertura": apertura, "cierre": apertura} for k in range(n)]


def test_filtro_por_historia_propia():
    assert sf.confiable(_dias(30, 2.0, 1.9), 1.5)
    assert not sf.confiable(_dias(30, 2.0, 0.2), 1.5)                          # abre casi sin moverse
    assert not sf.confiable(_dias(20, 2.0, 1.9) + _dias(10, 2.0, -1.0), 1.5)   # un tercio abrió para el otro lado
    assert not sf.confiable(_dias(5, 2.0, 2.0), 1.5)                           # pocos casos
    assert sf.confiable(_dias(3, 2.0, 2.0) + _dias(30, 1.0, 0.9), 1.5)         # papel tranquilo: mira movimientos chicos


def test_filtro_papel_flojo_se_nombra_sin_color_ni_porcentaje():
    s = sf.armar(_cart("MU"), PRECIOS, MAÑANA, lambda x: _res(BASE) if x == "MU" else None)
    assert "Sin precio confiable a esta hora: MU" in s["linea"] and "%" not in s["linea"] and "🔴" not in s["linea"]


def test_filtro_historia_no_usa_velas_posteriores_a_las_815():
    h = sf.historia(*sf.leer_velas(_res(BASE)))
    assert h[-1] == {"fecha": "2026-12-23", "var": -3.0, "apertura": -2.0, "cierre": 2.0}
