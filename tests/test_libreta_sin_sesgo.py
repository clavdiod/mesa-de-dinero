"""26/12/2026 (Clau): el peso del Comité no puede salir de dos días buenos ni de una libreta que olvida lo que sigue abierto."""
from datetime import date, timedelta

from mesa.agentes import comite
from mesa.nucleo import pronosticos as pr

HOY = date(2026, 12, 28)


def _p(origen, dias, estado, plazo=8, tk="NVDA", **k):
    f = HOY - timedelta(days=dias)
    return {"id": f"{origen}|{tk}|{dias}|{len(k)}", "origen": origen, "ticker": tk, "fecha": f.isoformat(), "vence": (f + timedelta(days=plazo)).isoformat(), "estado": estado, **k}


def test_dos_dias_buenos_no_dan_voto_doble():
    lib = [_p("anticipador_mundo", d, "se_dio", tk=f"T{i}") for d in (12, 13) for i in range(10)]
    assert "anticipador_mundo" not in comite.pesos_vivos(lib, {}, HOY)          # queda en x1
    st = {"anticipador_mundo": {"10": {"casos": 100, "aciertos": 52}}}
    assert comite.pesos_vivos(lib, st, HOY)["anticipador_mundo"]["peso"] == 1.08  # o en su estadística, si la tiene


def test_diez_fechas_si_cuentan():
    lib = [_p("ganadores", d, "se_dio" if d % 2 else "fallo") for d in range(10, 20)]
    assert comite.pesos_vivos(lib, {}, HOY)["ganadores"] == {"peso": 1.0, "acierto": 50, "casos": 10, "fuente": "pronósticos en vivo"}
    assert "ganadores" not in comite.pesos_vivos(lib[1:], {}, HOY)


def test_observacion_no_cuenta():
    lib = [_p("anticipador_mundo", d, "se_dio", observacion=True) for d in range(10, 25)]
    assert comite.pesos_vivos(lib, {}, HOY) == {}


def test_cumplidos_rapido_esperan_a_que_venza_el_plazo():
    maduros = [_p("anticipador_arg", d, "no_se_dio", plazo=29) for d in range(30, 42)]
    rapidos = [_p("anticipador_arg", d, "se_dio", plazo=29) for d in range(1, 25)]
    assert comite.pesos_vivos(maduros + rapidos, {}, HOY)["anticipador_arg"]["acierto"] == 0


def test_podar_no_borra_lo_que_sigue_en_plazo():
    ny = [_p("anticipo", d, "no_se_dio", plazo=0, tk=f"T{i}") for d in range(1, 31) for i in range(60)]
    arg = [_p("anticipador_arg", 25, "en_curso", plazo=29), _p("anticipador_arg", 26, "se_dio", plazo=29)]
    lib = ny + arg
    orden = [x["id"] for x in lib]
    assert pr.podar(lib, HOY) == 15 * 60
    assert lib[-2:] == arg and len({x["fecha"] for x in lib if x["origen"] == "anticipo"}) == 15
    assert max(x["fecha"] for x in lib) == "2026-12-27"                          # quedan las más nuevas
    assert [x["id"] for x in lib] == [i for i in orden if i in {x["id"] for x in lib}]
    assert pr.podar(lib, HOY) == 0


def test_abierto_con_plazo_vencido_no_se_borra():
    lib = [_p("mundo", 60, "en_curso", plazo=7)]
    assert pr.podar(lib, HOY) == 0 and len(lib) == 1


def test_anotar_ya_no_corta_en_600():
    lib = [_p("anticipo", 1, "en_curso", tk=f"T{i}") for i in range(700)]
    pr.anotar(lib, {"origen": "mundo", "ticker": "SPY", "fecha": "2026-12-28", "vence": "2027-01-04", "dir": 1, "objetivo_pct": 2})
    assert len(lib) == 701
