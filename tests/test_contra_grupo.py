"""30/12: el ranking mide también si la opinión le ganó al papel típico de su grupo, sin tocar votos ni niveles."""
from mesa.nucleo.almacen import AlmacenLocal
from mesa.nucleo.registro import CLAVE_GRUPO, Registro

FECHAS = [f"2026-11-{d:02d}" for d in range(2, 14)]  # 12 ruedas: se pueden medir las 2 primeras


def _armar(tmp_path, chicos=0):
    a = AlmacenLocal(tmp_path)
    # 11 papeles que suben 0%, 1%... 10% a las 10 ruedas: el típico sube 5%
    cierres = {f"P{i}": {f: 100.0 if k < 10 else 100.0 + i for k, f in enumerate(FECHAS)} for i in range(11)}
    grupos = {tk: "cedears" for tk in cierres}
    cierres["SOLO"] = {f: 100.0 for f in FECHAS}
    grupos["SOLO"] = "bonos"
    s = lambda ag, tk, d: {"agente": ag, "ticker": tk, "dir": d, "fuerza": 0.6, "precio": 100.0}
    xs = [s("optimista", "P1", 1), s("optimista", "P2", 1), s("bueno", "P10", 1), s("bueno", "P0", -1), s("bonista", "SOLO", 1), s("raro", "NOESTA", 1)]
    a.put(f"senales/{FECHAS[0]}", {f"{x['agente']}|{x['ticker']}": x for x in xs})
    return a, cierres, grupos


def test_subir_menos_que_el_grupo_no_es_ganarle(tmp_path):
    a, cierres, grupos = _armar(tmp_path)
    reg = Registro(a)
    reg.medir_contra_grupo(FECHAS, cierres, grupos)
    v = reg.contra_grupo()
    assert v["optimista"] == {"casos": 2, "gana_pct": 0.0, "promedio_pct": -3.5, "dias": 1}  # subieron, pero menos que el típico
    assert v["bueno"] == {"casos": 2, "gana_pct": 100.0, "promedio_pct": 5.0, "dias": 1}
    assert "bonista" not in v and "raro" not in v  # grupo de un solo papel, o papel sin grupo: no se mide


def test_no_cuenta_dos_veces_y_espera_las_10_ruedas(tmp_path):
    a, cierres, grupos = _armar(tmp_path)
    reg = Registro(a)
    a.put(f"senales/{FECHAS[5]}", a.get(f"senales/{FECHAS[0]}"))
    for _ in range(2):
        reg.medir_contra_grupo(FECHAS, cierres, grupos)
    assert list(a.get(CLAVE_GRUPO)) == [FECHAS[0]]


def test_solo_informa_no_cambia_nivel_ni_peso(tmp_path):
    a, cierres, grupos = _armar(tmp_path)
    a.put("ranking/stats", {ag: {"10": {"casos": 50, "aciertos": 30, "suma_ret": r}} for ag, r in (("optimista", 90.0), ("bueno", 10.0))})
    antes = {f["agente"]: (f["nivel"], f["peso"], f["vs_grupo"]) for f in Registro(a).ranking()}
    reg = Registro(a)
    reg.medir_contra_grupo(FECHAS, cierres, grupos)
    desp = {f["agente"]: (f["nivel"], f["peso"], f["vs_grupo"]) for f in reg.ranking()}
    assert {k: v[:2] for k, v in antes.items()} == {k: v[:2] for k, v in desp.items()}
    assert antes["bueno"][2] is None and desp["bueno"][2]["gana_pct"] == 100.0
