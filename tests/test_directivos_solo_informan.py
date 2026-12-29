"""29/12/2026 (Clau): las compras de directivos se miden y se muestran, pero nunca votan ni proponen una compra."""
from datetime import date, timedelta

from mesa.agentes import profesionales as P

H = {"20": {"exceso": 3.0}, "60": {"exceso": 3.0}}
PRUEBA = {"herramientas": {k: {"nombre": k, "activa": True, "plazo": 60, "horizontes": H} for k in P.HERRAMIENTAS}}
hay = lambda tk: True


def test_solas_no_votan_aunque_esten_guardadas_como_activas():
    assert P.senales({"KO": {"insiders": "x compró"}}, PRUEBA, hay) == []


def test_con_el_sector_queda_igual_que_el_sector_solo():
    con, = P.senales({"KO": {"insiders": "x compró", "sector": "líder"}}, PRUEBA, hay)
    solo, = P.senales({"KO": {"sector": "líder"}}, PRUEBA, hay)
    assert con.dict() == solo.dict() and con.datos["confirmacion"] and con.datos["herramientas"] == ["sector"]


def test_los_analistas_siguen_igual():
    s, = P.senales({"KO": {"analistas": "mejoran", "insiders": "x compró"}}, PRUEBA, hay)
    assert s.datos["herramientas"] == ["analistas"] and not s.datos["confirmacion"] and s.direccion == 1


def test_se_siguen_mostrando():
    c = {"ticker": "KO", "quien": "Perez", "cargo": "CEO", "valor": 250000, "operacion": "2026-12-20"}
    assert "250.000" in P.lista_hoy({"KO": 70.0}, {}, [c], {}, [])["KO"]["insiders"]


def test_el_examen_de_los_viernes_las_mide_pero_no_las_activa(monkeypatch):
    fs = [(date(2022, 1, 3) + timedelta(days=i)).isoformat() for i in range(1600)]
    precios = {f"P{j}": [[f, 100.0 + i * .001] for i, f in enumerate(fs)] for j in range(30)}
    ins = []
    for j in range(5):  # suben 10% justo después de cada compra: pasarían el examen
        s = precios[f"P{j}"]
        for n in range(20, 1500, 70):
            for i in range(n + 5, len(s)):
                s[i][1] *= 1.1
            ins.append({"ticker": f"P{j}", "presentado": fs[n], "valor": 200_000})
    correr = lambda: P.entrenar(precios, {}, {}, {}, ins)["herramientas"]["insiders"]
    r = correr()
    assert r["horizontes"][20]["casos"] >= 30 and r["activa"] is False
    monkeypatch.setattr(P, "SOLO_INFORMAN", set())
    assert correr()["activa"] is True  # sin el cambio, con estos datos sí se activaba
