"""27/12/2026 (pedido de Clau): al llegar al objetivo, ¿a qué distancia del máximo conviene la alarma de "dejar correr"?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados:
  Compra cualquiera (una por papel cada 60 ruedas, arriba de su media de 200). El caso empieza el día que cierra en el objetivo o más arriba
  (principal +12%; se muestran +8% y +20%) dentro de las 60 ruedas de la compra, sin haber cerrado antes 8% abajo. Se sigue 60 ruedas.
  (La mesa usa "dejar correr" solo en ideas de los analistas, que duran 60 ruedas como mucho; no en las posiciones a meses.)
  Alarma de hoy: el mayor de compra, objetivo -3%, máximo del día -6% y compra + mitad de lo mejor ganado; nunca baja.
  Distancias: 6, 8, 10, 12, 15, 20, 25 y 30% debajo del máximo, nunca debajo de la compra. También: solo la mitad de lo ganado, solo la compra, 3 y 5 ATR.
  Se decide con el cierre y se vende al día siguiente (EE.UU. apertura, ARG cierre). Lo vendido va al promedio del grupo (costo 1,2%) o queda quieto.
ELEGIR en la ESCUELA (papeles CEDEAR, 2002 a 2016): entre las que mejoran 5 puntos o más el peor 5% de mantener, la de mayor promedio entre
  "reinvierte" y "quieta". EXAMEN: S&P 500 fuera de CEDEARs (2002 a hoy) y CEDEARs desde 12/2016.
  Sirve si en los DOS exámenes le gana a la alarma de hoy reinvirtiendo, con el rango 95% (por semestres) sobre cero.
Límites: solo papeles que hoy existen (favorece a las distancias amplias); parte de estos papeles ya se miró para otra pregunta; no rehace noticias ni votos.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

HP, COSTO, r2 = 60, 1.2, A.r2


def eventos(P, a, z, meta):
    """(día del objetivo, papel, precio de compra, mejor precio hasta ese día)"""
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; d, j = A.casos(P, "compra", 0, len(C)); b = en[d + 1, j]
    t = d[:, None] + np.arange(1, HP + 1); c = C[t, j[:, None]]; si, no = c >= b[:, None] * meta, c <= b[:, None] * .92
    ps, pn = np.where(si.any(1), si.argmax(1), 999), np.where(no.any(1), no.argmax(1), 999)
    k = (ps < pn); d, j, b, ps = d[k], j[k], b[k], ps[k]; e = d + 1 + ps
    mh = np.array([H[x + 2: y + 1, q].max() if y > x + 1 else C[y, q] for x, y, q in zip(d, e, j)]); mh = np.maximum(mh, C[e, j])
    k = (e >= a) & (e < min(z, len(C) - HP - 2)); return e[k], j[k], b[k], mh[k]


def seguir(P, G, e, j, b, mh, meta, atr):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; n = np.arange(len(e)); k = np.arange(1, HP - 1); t = e[:, None] + k; jj = j[:, None]
    p0 = en[e + 1, j]; c = C[t, jj]; m = np.maximum(np.maximum.accumulate(H[t, jj], 1), mh[:, None]); b_ = b[:, None]
    # la alarma del día t usa el máximo hasta la rueda anterior: así la pone la mesa antes de que toque
    m = np.hstack([mh[:, None], m[:, :-1]]); mitad = b_ + (m - b_) / 2
    niv = {"hoy": np.maximum.reduce([np.broadcast_to(b_, m.shape), np.broadcast_to(b_ * meta * .97, m.shape), m * .94, mitad])}
    niv.update({f"max_{q}": np.maximum(b_, m * (1 - q / 100)) for q in (6, 8, 10, 12, 15, 20, 25, 30)})
    niv.update(mitad_ganancia=mitad, solo_compra=np.broadcast_to(b_, m.shape))
    niv.update({f"atr_{q}": np.maximum(b_, m - q * atr[e, j][:, None]) for q in (3, 5)})
    fin = C[e + HP, j] / p0; I = np.exp(G); o = {"mantener": (fin, fin, np.full(len(e), HP), n < 0, C[e + HP, j] / b)}
    for q, v in niv.items():
        h = c <= v; hay = h.any(1); x = e + 1 + np.where(hay, h.argmax(1), 0) + 1; px = en[x, j]
        o[q] = (np.where(hay, px / p0 * (1 - COSTO / 100) * I[e + HP] / I[x], fin), np.where(hay, px / p0 * (1 - COSTO / 200), fin), np.where(hay, x - e, HP), hay, np.where(hay, px, C[e + HP, j]) / b)
    return o


def medir(nom, P, fe, desde="0", hasta="9", metas=(1.12, 1.08, 1.20)):
    C, H, L = P["C"], P["H"], P["L"]; R = np.random.default_rng(20261227); pc = atras(C, 1)
    with np.errstate(all="ignore"):
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / pc - 1, -.6, .6), axis=1))).cumsum(); atr = rol(np.fmax(H, pc) - np.fmin(L, pc), 14, "mean")
    a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); todo = {}
    for meta in metas:
        e, j, b, mh = eventos(P, a, z, meta)
        if len(e) < 40: print("@@", nom, meta, "pocos", len(e)); continue
        o = seguir(P, G, e, j, b, mh, meta, atr); y0 = o["hoy"]; res = {}
        print("@@", nom, json.dumps({"objetivo": r2(meta * 100 - 100), "n": len(e), "papeles": len(set(j)), "semestres": len(set(s[e])), "desde": fe[e.min()], "hasta": fe[e.max()]}), flush=True)
        for k, (ro, ca, du, hay, fb) in o.items():
            res[k] = f = {"alarma": k, "reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "peor5_quieta": r2(A.peor(ca) * 100 - 100),
                "sale_vs_compra": r2(fb.mean() * 100 - 100), "saltan": r2(hay.mean() * 100), "dura_mediana": r2(np.median(du)), "contra_hoy": [r2((ro - y0[0]).mean() * 100), A.rango((ro - y0[0]) * 100, s[e], R)],
                "contra_hoy_quieta": [r2((ca - y0[1]).mean() * 100), A.rango((ca - y0[1]) * 100, s[e], R)]}
            print("@@", nom, r2(meta * 100 - 100), json.dumps(f), flush=True)
        todo[meta] = res
    return todo


def elegir(res):
    ok = {k: (v["reinvierte"] + v["quieta"]) / 2 for k, v in res.items() if k not in ("mantener", "hoy") and v["peor5"] - res["mantener"]["peor5"] >= 5}
    return max(ok, key=ok.get) if ok else None


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); el = elegir(medir("ESCUELA", P, spy, hasta="2016-07")[1.12]); print("@@ ELEGIDA", el, flush=True)
    x2 = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); x1 = medir("EXAMEN_SP", P, spy)
    if el: print("@@ VARA", {n: x[1.12][el]["contra_hoy"][1][0] > 0 for n, x in (("sp", x1), ("cedears", x2))}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
