"""31/12/2026: bonos de provincias en "Para cobrar", con visto del supervisor y del auditor antes de avisar."""
import json
from datetime import date, timedelta

import pytest

from mesa.agentes import noticias_pagador as np_, provincias as pv, renta_fija as rf

HOY = date(2027, 1, 4)
H = HOY.isoformat()
# cronograma real de Santa Fe 2034 (BYMA, 30/12/2026)
SF = [(f"{a}-{m}-11", {2032: 3.0375, 2033: 2.025, 2034: 1.0125}.get(a, 4.05), 25.0 if m == "12" and a >= 2031 else 0.0) for a in range(2027, 2035) for m in ("06", "12")]


def bono(em="SANTA FE", b="SFD34", tir=9.9, pagos=SF, **k):
    return {"emisor": em, "descripcion": "Tasa Fija - USD", "segmento": "pro", "moneda": "USD", "ley": "NY", "tir": tir, "base": b,
            "flujos": [{"fecha": f, "interes": i, "amortizacion": a} for f, i, a in pagos], **k}


def on(anio, cupon):
    return {"moneda": "USD", "descripcion": f"EMP{cupon}", "flujos": [{"fecha": f"{a}-{m}-10", "interes": cupon / 2, "amortizacion": 100 if (a, m) == (anio, "12") else 0}
                                                                  for a in range(2027, anio + 1) for m in ("06", "12")]}


ONS = {"AAAAD": on(2032, 7.8), "BBBBD": on(2032, 8.2), "CCCCD": on(2032, 8.5)}


def armar(prov=None, tengo=(), malas=(), **precio):
    pan = {t: [100, 0, 99.9, 100.0, "ons"] for t in ONS}
    prov = prov or {"SFD4D": bono()}
    pan.update({t: precio.get(t, [92.39, 0, 92.3, 92.4, "bonos"]) for t in prov})
    r = rf.proponer(pan, ONS, prov, HOY, set(malas), set(tengo))
    for g in ("provincias", "provincias_mias"):
        for x in r[g]:
            x["noticias"] = {"revisado": True, "n": 12, "serias": [], "grave": False}
    return r


def serie(v=800, antes=950):
    return {(HOY - timedelta(days=60 - i)).isoformat(): antes + (v - antes) * i / 60 for i in range(61)}


def ver(r, rp=None, malas=(), fecha=H):
    pv.evaluar(r, HOY, fecha, serie() if rp is None else rp, set(malas)); return r["provincias"][0]["control"]


def test_santa_fe_entra_como_provincia_y_no_como_tesoro():
    r = armar(); x = r["provincias"][0]
    assert (x["ticker"], x["base"], x["emisor"], x["lamina_minima"]) == ("SFD4D", "SFD34", "SANTA FE", 1000)
    assert x["anios"] < 9 and abs(x["tir"] - 10) < .3 and not r["soberanos"]
    assert x["ejemplo"]["nominales"] == 1000 and x["ejemplo"]["cobras_12m"] == 81.0


def test_pasa_los_dos_controles():
    c = ver(armar())
    assert c["ok"], c
    assert -2 < c["si_sube_riesgo"] < 2


@pytest.mark.parametrize("rp,dice", [({}, "no hay riesgo país"), (serie(1100, 1100), "arriba de"), (serie(900, 600), "subió"),
                                     ({k.replace("2027", "2020").replace("2026", "2020"): v for k, v in serie().items()}, "no hay riesgo país")])
def test_riesgo_pais_frena(rp, dice):
    c = ver(armar(), rp)
    assert not c["ok"] and any(dice in m for m in c["supervisor"])


def test_puntas_minimo_y_noticias_frenan():
    assert any("puntas" in m for m in ver(armar(SFD4D=[92, 0, 91, 92.4, "bonos"]))["supervisor"])
    assert not armar(SFD4D=[92, 0, 88, 92.4, "bonos"])["provincias"]  # más de 2%: ni se muestra (Córdoba 2035 el 30/12)
    assert any("mínimo" in m for m in ver(armar({"SJO5D": bono("SAN JUAN", "SJO35")}))["supervisor"])
    r = armar(); r["provincias"][0]["noticias"] = {"revisado": False, "n": 0, "serias": []}
    assert any("noticias" in m for m in ver(r)["supervisor"])


def test_auditor_frena_por_datos():
    assert any("no es de hoy" in m for m in ver(armar(), fecha="2026-12-30")["auditor"])
    assert any("no coincide" in m for m in ver(armar({"SFD4D": bono(tir=6.8)}))["auditor"])
    assert any("ya lo tenés" in m for m in ver(armar(tengo={"SFD34"}))["auditor"])
    assert any("incompleto" in m for m in ver(armar({"SFD4D": bono(pagos=SF[:-1] + [("2034-12-11", 26.0, 0.0)])}))["auditor"])


def test_otros_bonos_en_dolares_no_se_cuelan():
    bop = {**bono("BANCO CENTRAL", "BPOC7"), "segmento": "bop"}
    r = armar({"SFD4D": bono(), "BPC7D": bop}, BPC7D=[104, 0, 104.4, 104.9, "bonos"])
    assert [x["ticker"] for x in r["provincias"]] == ["SFD4D"] and not r["soberanos"]


def test_avisa_una_vez_y_repite_a_los_30_dias(almacen):
    almacen.put("macro/series", {"series": {"riesgo_pais": serie()}}); mandados = []
    av = lambda a, t, x, i: mandados.append((t, x))
    assert pv.correr(almacen, armar(), HOY, "17:40", H, set(), av) == 1
    assert "SFD34" in mandados[0][0] and "US$ 81 en 12 meses" in mandados[0][1] and "no está probada" in mandados[0][1]
    assert almacen.get("ui/alertas")[0]["tipo"] == "para_cobrar"
    assert pv.correr(almacen, armar(), HOY, "17:40", H, set(), av) == 0
    almacen.put("renta_fija/provincias_avisos", {"SFD34": (HOY - timedelta(days=31)).isoformat()})
    assert pv.correr(almacen, armar(), HOY, "17:40", H, set(), av) == 1


def test_si_lo_tengo_y_le_bajan_la_nota_avisa_para_revisar(almacen):
    almacen.put("macro/series", {"series": {"riesgo_pais": serie()}}); m = []
    assert pv.correr(almacen, armar(tengo={"SFD34"}, malas={"SFD34"}), HOY, "17:40", H, {"SFD34"}, lambda a, t, x, i: m.append((t, x))) == 1
    assert "revisar" in m[0][0] and "calificación" in m[0][1] and "Comprá" not in m[0][1]


def test_noticias_de_provincia_solo_de_su_deuda():
    q = np_.a_quien_buscar("Provincia: Santa Fe")
    tit = [{"titulo": t, "fecha": "2027-01-02"} for t in ("Incendio en un depósito de Santa Fe", "Allanan una casa en Santa Fe por estafa",
                                                         "Santa Fe entró en default con su bono 2034", "Santa Fe reestructura su deuda")]
    s = np_.clasificar(tit, q["titulo"], q.get("sin"), q.get("exige"))
    assert {x["motivo"] for x in s} == {"no pagó o puede no pagar", "quiere cambiar su deuda"}
    json.dumps(s)


def test_san_juan_de_republica_dominicana_no_cuenta():
    q = np_.a_quien_buscar("Provincia: San Juan")
    t = [{"titulo": "Gobierno pagará más de RD$400 millones por deuda acumulada en San Juan, impaga desde 2023", "fecha": "2026-09-25"},
         {"titulo": "San Juan reestructura su deuda en dólares", "fecha": "2026-12-01"}]
    assert [x["motivo"] for x in np_.clasificar(t, q["titulo"], q.get("sin"), q.get("exige"))] == ["quiere cambiar su deuda"]
