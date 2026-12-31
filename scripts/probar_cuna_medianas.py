"""31/12/2026 (Clau): ¿la cuña con pisos GRANDES (13 semanas) sirve para vender papeles sueltos? SOLO PRUEBA, fuentes públicas. NO mezclar en main.

En probar_cuna.py esa variante, agregada después y solo informativa, dio CEDEARs -3,00 y S&P 500 -1,36 a 26 semanas contra el grupo. Se encontró mirando, así que ahí
no se puede confirmar. Fijado ANTES de mirar: la misma regla sin tocar (ROTURA K13), en empresas que esta regla nunca vio: S&P 400 y S&P 600 sin CEDEARs ni S&P 500, desde 2002.
PASA si en el S&P 400 Y en el S&P 600, a 26 semanas, rinde 1,2 puntos o más por debajo del grupo, con el rango 95% entero bajo cero, y sigue bajo cero en el 30% final.
"""
import io, os, sys, time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_cuna as K
import probar_permutacion as PP


def lista(url):
    from mesa.datos.gratis import _S
    tx = _S.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (prueba personal)"}).text
    for t in pd.read_html(io.StringIO(tx)):
        c = [x for x in t.columns if str(x).strip().lower() in ("symbol", "ticker symbol", "ticker")]
        if c and len(t) > 300: return sorted({str(x).strip().upper() for x in t[c[0]]})
    raise SystemExit("sin lista: " + url)

def main():
    from mesa.datos import gratis
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"
    ced, g5, g4, g6 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400)), lista(w.format(600))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; ok = []
    for nom, g in (("SP400", set(g4) - set(g5)), ("SP600", set(g6) - set(g5) - set(g4))):
        g = sorted(g - set(ced)); s = {t: x for t, v in A.bajar(g, "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 700}
        P, _ = PP.panel(s, spy); Q, fe = K.semanal(P, spy); r = K.medir(nom, Q, fe, K.juntar(Q)).get("ROTURA K13", {}); m, u = r["a26"]["contra_lo_normal"]
        ok.append(bool(m <= -1.2 and u[1] < 0 and r["final_30"][1] < 0))
    print("@@ VARA MEDIANAS [S&P 400, S&P 600]", ok, flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
