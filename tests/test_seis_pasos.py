"""23/12: los 6 pasos de las tasas. Solo informa; lo que falta se dice."""
from datetime import date, timedelta

from mesa.agentes import seis_pasos as S

HOY = date(2026, 12, 23)


def serie(antes, ahora, n=30, fin=date(2026, 12, 21)):
    """n días seguidos en `antes` y el último en `ahora`."""
    d = {(fin - timedelta(days=i)).isoformat(): antes for i in range(1, n)}
    return {**d, fin.isoformat(): ahora}


def reales():
    # valores publicados el 21/12/2026
    return {"fed_piso": serie(4.0, 4.0), "fed_techo": serie(4.25, 4.25), "m3": serie(4.4, 4.45), "a2": serie(4.76, 4.86),
            "a10": serie(5.04, 5.02), "a30": serie(5.40, 5.41), "real10": serie(2.8, 2.87), "HYG": serie(80, 81.6),
            "IEI": serie(100, 100), "LQD": serie(100, 100.2), "IEF": serie(100, 100)}


def test_dia_real():
    r = S.armar(HOY, reales(), serie(1067, 792, fin=HOY))
    assert [p["n"] for p in r["pasos"]] == [1, 2, 3, 4, 5, 6]
    assert [p["color"] for p in r["pasos"]] == ["rojo", "verde", "amar", "amar", "verde", "verde"]
    assert "4,86%" in r["pasos"][0]["texto"] and "+0,73" in r["pasos"][0]["texto"]
    assert "2,87 de tasa real y 2,15 de inflación" in r["pasos"][2]["texto"]
    assert "cerca de 14%" in r["pasos"][5]["texto"] and "(1067)" in r["pasos"][5]["texto"]
    assert r["pasos"][0]["fecha"] == "2026-12-21"


def test_curva_invertida_2022():
    s = {"m3": serie(4.4, 4.42), "a2": serie(4.4, 4.41), "a10": serie(3.8, 3.88)}
    assert S.paso_curva(s, HOY)["titulo"] == "invertida"


def test_motor_y_prima():
    s = {"a2": serie(4, 4), "a10": serie(4, 4.3), "a30": serie(4.5, 4.9), "real10": serie(2, 2.25)}
    assert S.paso_motor(s, HOY)["titulo"] == "subió por la tasa real"
    assert S.paso_prima(s, HOY)["color"] == "rojo"
    s["real10"] = serie(2, 2.05)
    assert S.paso_motor(s, HOY)["titulo"] == "subió por la inflación esperada"
    s["a2"] = serie(4, 4.5)  # subió todo por la Fed: no es prima
    assert S.paso_prima(s, HOY)["color"] == "amar"


def test_sin_dato_y_viejo():
    r = S.armar(HOY, {}, None)
    assert all(p["titulo"] == "sin dato" and p["color"] == "" for p in r["pasos"]) and r["resumen"] == "Sin datos hoy."
    viejo = {k: {f: v for f, v in x.items() if f < "2026-12-05"} for k, x in reales().items()}
    assert S.paso_fed(viejo, HOY)["titulo"] == "sin dato"
    r = S.armar(HOY, {k: v for k, v in reales().items() if k != "HYG"}, None)
    assert "2 sin dato" in r["resumen"]


def test_no_mira_el_futuro():
    assert S._ult({"2026-12-22": 1.0, "2026-12-24": 9.0}, HOY) == ("2026-12-22", 1.0)


def test_credito():
    s = {"HYG": serie(80, 78.8), "IEI": serie(100, 100), "LQD": serie(100, 100), "IEF": serie(100, 100)}
    assert S.paso_credito(s, HOY)["color"] == "rojo" and "-1,5%" in S.paso_credito(s, HOY)["texto"]
    s["IEI"] = serie(100, 98.5)  # cayó igual que el Tesoro: fue la tasa, no el crédito
    assert S.paso_credito(s, HOY)["color"] == "amar"


def test_lectores():
    t = S.leer_tesoro('Date,"3 Mo","2 Yr","10 Yr"\n12/21/2026,4.45,4.86,5.02\n12/18/2026,4.44,N/A,4.98\n', {"3 Mo": "m3", "2 Yr": "a2", "10 Yr": "a10"})
    assert t["a2"] == {"2026-12-21": 4.86} and t["a10"]["2026-12-18"] == 4.98
    f = S.leer_fed({"refRates": [{"effectiveDate": "2026-12-21", "targetRateFrom": 4.0, "targetRateTo": 4.25}, {"effectiveDate": "x"}]})
    assert f == {"fed_piso": {"2026-12-21": 4.0}, "fed_techo": {"2026-12-21": 4.25}}


def test_si_cae_una_fuente_siguen_las_demas():
    def web(u):
        if "newyorkfed" in u or "real" in u:
            raise OSError
        return "Date,3 Mo,2 Yr,10 Yr,30 Yr\n12/21/2026,4.45,4.86,5.02,5.41\n"
    s = S.bajar(HOY, web, lambda f: {}["x"])
    assert s["a30"] == {"2026-12-21": 5.41} and "HYG" not in s and "fed_piso" not in s
