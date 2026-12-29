"""29/12: ONs para cobrar. Comparar con parecidas, respetar el mínimo, plazo hasta 7 años y calculadora por monto."""
import json
import shutil
import subprocess
from datetime import date

import pytest

from mesa.agentes import renta_fija as rf
from mesa.nucleo.config import RAIZ

HOY = date(2026, 12, 29)


def _flujo(emisor, anio, cupon, mes=6, **k):
    fl = [{"fecha": f"{a}-{m:02d}-10", "interes": cupon / 2, "amortizacion": 100 if (a, m) == (anio, mes) else 0}
          for a in range(2026, anio + 1) for m in sorted((mes, mes + 6)) if (a, m) <= (anio, mes)]
    return {"moneda": "USD", "descripcion": emisor, "flujos": fl, "ley": "Nueva York", "sector": "Energía", **k}


def _armar(**cupones):
    fl = {tk: _flujo(tk[:3] + "SA", 2032, c) for tk, c in cupones.items()}
    return {tk: [100, 0, 99.8, 100.0, "ons"] for tk in fl}, fl


def test_la_que_rinde_demasiado_avisa_y_va_al_final():
    pan, fl = _armar(AAAAD=7, BBBBD=7.5, CCCCD=8, DDDDD=12)
    ons = rf.proponer(pan, fl, {}, HOY)["ons"]
    assert [x["ticker"] for x in ons] == ["CCCCD", "BBBBD", "AAAAD", "DDDDD"]
    assert ons[-1]["parecidas"]["demasiado"] and ons[-1]["parecidas"]["n"] == 3
    assert not any(x["parecidas"]["demasiado"] for x in ons[:-1])
    assert ons[0]["ley"] == "Nueva York"


def test_con_pocas_parecidas_no_compara():
    pan, fl = _armar(AAAAD=7, DDDDD=12)
    assert all(x["parecidas"] is None for x in rf.proponer(pan, fl, {}, HOY)["ons"])


def test_vista_2033_entra_con_su_minimo_y_mas_de_7_anios_no():
    fl = {"VSCVD": _flujo("VISTA", 2033, 8.5), "LLLLD": _flujo("LARGA", 2034, 8)}
    pan = {"VSCVD": [105.3, 0, 105.25, 105.3, "ons"], "LLLLD": [100, 0, 99.8, 100, "ons"]}
    ons = rf.proponer(pan, fl, {}, HOY)["ons"]
    assert [x["ticker"] for x in ons] == ["VSCVD"]
    assert ons[0]["lamina_minima"] == 1000 and ons[0]["ejemplo"]["nominales"] == 1000


def test_ejemplo_no_compra_menos_del_minimo():
    x = {"precio": 105.3, "lamina_minima": 1000, "cronograma": []}
    assert rf.ejemplo(x, 1000)["nominales"] == 0 and rf.ejemplo(x, 2200)["nominales"] == 2000


def _js(expr):
    if not shutil.which("node"):
        pytest.skip("sin node")
    r = subprocess.run(["node", "-e", f"const o=require({json.dumps(str(RAIZ / 'web' / 'ons.js'))});console.log(JSON.stringify({expr}))"],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


V = json.dumps({"ticker": "VSCVD", "precio": 105.3, "lamina_minima": 1000, "cronograma": [
    {"fecha": "2027-06-10", "renta": 4.25, "amortizacion": 0, "total": 4.25}, {"fecha": "2027-12-10", "renta": 4.25, "amortizacion": 0, "total": 4.25},
    {"fecha": "2028-06-12", "renta": 4.25, "amortizacion": 0, "total": 4.25}]})


def test_calculadora_por_monto():
    c = _js(f"o.calcularON({V}, 2500)")
    assert c["nominales"] == 2000 and [p["total"] for p in c["pagos"]] == [85, 85, 85]
    assert round(c["costo"], 2) == 2118.64 and round(c["sobra"], 2) == 381.36
    corto = _js(f"o.calcularON({V}, 1000)")
    assert not corto["alcanza"] and round(corto["minimo"], 2) == 1059.32


def test_calendario_reparte_y_solo_cuenta_12_meses():
    otra = json.dumps({"ticker": "PLC4D", "precio": 100, "cronograma": [{"fecha": "2027-06-30", "renta": 4, "amortizacion": 0, "total": 4}]})
    c = _js(f"o.calendarioON([{V}, {otra}], 2400, '2026-12-30')")
    assert c["parte"] == 1200 and [m["mes"] for m in c["meses"]] == ["2027-06", "2027-12"]
    assert round(c["meses"][0]["total"], 2) == round(42.5 + 1192 * 0.04, 2)
