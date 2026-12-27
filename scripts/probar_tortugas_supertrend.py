"""27/12/2026 (pedido de Clau, por un tweet con un repositorio de 5.806 estrategias): las dos ideas de ahí que la mesa no había probado.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
1) TORTUGAS, solo compra. Señal: cierra arriba del máximo de las 55 ruedas previas. Salida: cierra debajo del mínimo de las 20 previas. Sin plazo ni objetivo.
   Se decide al cierre y se opera al día siguiente (EE.UU. apertura; argentinas, en dólares CCL y con US$ 100.000 por día o más, al cierre). Comisión 1,2%.
   Un papel no se repite mientras está abierto. Lo abierto al final se valúa al último cierre.
   Variantes que solo informan: sistema 20/10, con tope a 2 ATR, solo arriba de la media de 200, salida 55/55.
   Medidas: neto; contra el grupo (promedio de todos en las mismas ruedas, sin comisión); contra 3 papeles sorteados ese día, también en suba (arriba de su media
   de 50 y de su mínimo de 20) pero sin la señal y con la misma salida; y contra comprar lo mismo y mantenerlo 120 ruedas (lo vendido pasa al grupo). Cartera como en Kell.
   Vara: sirve si en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002) el neto es > 0 y le gana al grupo, rango 95% (por semestres) sobre cero.
   Testigo: "tramposa" (elige mirando el futuro) tiene que pasar.
2) SUPERTREND como alarma de venta, con los mismos casos y el mismo sistema que probar_sistema_alarmas.py: compra cualquiera arriba de su media de 200, una por
   papel cada 60 ruedas; objetivo +12%; se sigue 60 ruedas (120 informa). Banda = (máximo+mínimo)/2 - k x ATR de 10 ruedas; solo sube; se mira la del día anterior.
   HOY = lo que hace la mesa: tope 8%, mitad de lo ganado desde +5%, y al llegar al objetivo 20% debajo del máximo, nunca debajo de la compra ni de la alarma ya puesta.
   ST3 = igual hasta el objetivo; después, la banda con k=3 en lugar del 20% (mismos pisos).  ST8 = igual con k=8 (distancia parecida al 20%, pero según cuánto se mueve el papel).
   ST3_SOLA, ST8_SOLA = la banda desde la compra y nada más (informan).
   Vara: ST3 o ST8 sirven si en los DOS exámenes le ganan a HOY reinvirtiendo con el rango 95% (por semestres) sobre cero.
Límite: solo papeles que hoy existen (favorece a mantener y al grupo).
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_kell as KE
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2


def atr(P, n):
    pc = atras(P["C"], 1); return rol(np.fmax(P["H"], pc) - np.fmin(P["L"], pc), n, "mean")


def operar(P, sal, t, j, tope=None):
    """Entra en t+1; sale el día siguiente al primer cierre (desde la entrada) que da la salida. -> (e, pe, s, ps, motivo)"""
    X, C = P[PP.OPC["entrada"]], P["C"]; e = t + 1; n = len(C); m = sal[e:n - 1, j]
    if tope is not None: m = m | (C[e:n - 1, j] <= tope)
    k = int(m.argmax()) if len(m) else 0
    if len(m) and m[k]: return e, X[e, j], e + k + 1, X[e + k + 1, j], "salida"
    return e, X[e, j], n - 1, C[-1, j], "abierta"


def tortugas(nom, P, fe, desde="0", hasta="9"):
    H, L, C, V = (P[k] for k in "HLCV"); R = np.random.default_rng(20261227); X = P[PP.OPC["entrada"]]
    with np.errstate(all="ignore"):
        I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
        mx = lambda n: atras(rol(H, n, "max"), 1); mn = lambda n: atras(rol(L, n, "min"), 1)
        F5, F20 = PP.futuro(P, 5), PP.futuro(P, 20); ok = np.isfinite(F5); a20 = atr(P, 20); K = {"vr": np.nan_to_num(V / atras(rol(V, 20, "mean"), 1))}
        S55, S20 = C > mx(55), C > mx(20); s20, s10, s55 = C < mn(20), C < mn(10), C < mn(55); m20, m10, m55 = mn(20), mn(10), mn(55)
        cand = ok & ~S55 & (C > rol(C, 50, "mean")) & (C > m20); arr = C > rol(C, 200, "mean")
        var = {"TORTUGAS 55/20": (S55, s20, m20, 0), "20/10": (S20, s10, m10, 0), "55/20 con tope 2 ATR": (S55, s20, C - 2 * a20, 2),
               "55/20 arriba de la media de 200": (S55 & arr, s20, m20, 0), "55/55": (S55, s55, m55, 0), "tramposa": (S55 & (F20 > 5), s20, m20, 0)}
    a, z = max(201, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta)))
    sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}
    print("@@", nom, json.dumps({"papeles": C.shape[1], "desde": fe[a], "hasta": fe[z]}), flush=True)
    for k, (S, sal, st, tp) in var.items():
        ops = []
        for j in range(C.shape[1]):
            lib = -1
            for t in np.flatnonzero(S[a:z, j] & ok[a:z, j]) + a:
                if t < lib or not st[t, j] < X[t + 1, j]: continue
                r = operar(P, sal, t, j, st[t, j] if tp else None); ops.append((t, j, *r)); lib = r[2]
        if len(ops) < 60: print("@@", nom, k, "pocas", len(ops)); continue
        T, J, E, s = (np.array([o[i] for o in ops]) for i in (0, 1, 2, 4)); pe, ps = np.array([o[3] for o in ops]), np.array([o[5] for o in ops])
        n = (ps / pe - 1) * 100 - COSTO; ini = E - 1 if PP.OPC["entrada"] == "O" else E; g = n - (np.exp(I[np.maximum(s, ini)] - I[ini]) - 1) * 100
        f = {"regla": k, "n": len(ops), "neto": r2(n.mean()), "neto_rango95": A.rango(n, sem[T], R), "mediana": r2(np.median(n)), "ganan_pct": r2((n > 0).mean() * 100),
             "ganadora_y_perdedora": [r2(n[n > 0].mean()), r2(n[n <= 0].mean())], "ruedas": r2(np.mean(s - E)), "contra_grupo": r2(g.mean()), "contra_grupo_rango95": A.rango(g, sem[T], R),
             "sin_5pct_mejores": r2(np.sort(n)[: -max(1, len(n) // 20)].mean()), "peor5": r2(A.peor(n)), "abiertas": sum(o[6] == "abierta" for o in ops)}
        # misma compra, mantenida 120 ruedas; lo vendido antes pasa al grupo (otra comisión)
        q = np.flatnonzero(E + 120 < len(C)); fin = E[q] + 120; antes = s[q] < fin; man = C[fin, J[q]] / pe[q]
        rot = np.where(antes, ps[q] / pe[q] * (1 - COSTO / 100) * np.exp(I[fin] - I[np.minimum(s[q], fin)]), man); d = (rot - man) * 100
        f["contra_mantener_120"] = [r2(d.mean()), A.rango(d, sem[T[q]], R), {"peor5_vendiendo": r2(A.peor(rot) * 100 - 100), "peor5_manteniendo": r2(A.peor(man) * 100 - 100)}]
        if k == "TORTUGAS 55/20":
            dif, tr = [], []
            for (t, *_), x in zip(ops, n):
                c = np.flatnonzero(cand[t])
                if len(c) < 3: continue
                y = [(r[3] / r[1] - 1) * 100 - COSTO for r in (operar(P, sal, t, w) for w in R.choice(c, 3, replace=False))]; dif.append(x - np.mean(y)); tr.append(sem[t])
            f["contra_sorteados"] = [r2(np.mean(dif)), A.rango(np.array(dif), np.array(tr), R)]
        if k != "tramposa":
            c = KE.cartera(ops, P, K, st, I, a, z); f["cartera"] = {("tortugas" if x == "kell" else x): v for x, v in c.items()}
        f["pasa"] = bool(n.mean() > 0 and f["contra_grupo_rango95"][0] > 0); res[k] = f; print("@@", nom, json.dumps(f, ensure_ascii=False), flush=True)
    return res


def supertrend(nom, P, fe, desde="0", hasta="9"):
    C, H, L, en = P["C"], P["H"], P["L"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261227); out = {}
    with np.errstate(all="ignore"): G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    I = np.exp(G); a10 = atr(P, 10); d, j = A.casos(P, "compra", np.searchsorted(fe, desde), np.searchsorted(fe, hasta))
    if len(d) < 60: print("@@", nom, "pocos", len(d)); return out
    s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])[d]; b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); jj = j[:, None]
    for HP in (60, 120):
        k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, jj]; fin = C[d + HP, j] / b
        # todo con datos hasta la rueda anterior: la alarma ya estaba puesta cuando toca
        m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
        banda = {x: np.maximum.accumulate(((H + L) / 2 - x * a10)[t - 1, jj], 1) for x in (3, 8)}
        tope = np.broadcast_to(B * .92, m.shape); mitad = np.where(m >= B * 1.05, B + (m - B) / 2, tope)
        si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1)
        piso = np.maximum(B, mitad[n, q][:, None])
        niv = {"HOY": np.where(toco, np.maximum(piso, m * .8), mitad), "ST3": np.where(toco, np.maximum(piso, banda[3]), mitad), "ST8": np.where(toco, np.maximum(piso, banda[8]), mitad),
               "ST3_SOLA": banda[3], "ST8_SOLA": banda[8]}
        o = {"MANTENER": (fin, fin, n < 0)}
        for x, v in niv.items():
            h = c <= v; hay = h.any(1); e = d + 1 + np.where(hay, h.argmax(1), 0) + 1; p = en[e, j] / b
            o[x] = (np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin), np.where(hay, p * (1 - COSTO / 200), fin), hay)
        y = o["HOY"]; res = {}; lle = si.any(1); dist = {x: r2(np.nanmedian((1 - banda[x] / np.fmax(m, c))[toco]) * 100) for x in banda}
        print("@@", nom, json.dumps({"ruedas": HP, "n": len(d), "papeles": len(set(j)), "llegan_al_objetivo": r2(lle.mean() * 100), "distancia_mediana_al_maximo_ya_en_objetivo": dist, "desde": fe[d.min()], "hasta": fe[d.max()]}), flush=True)
        for x, (ro, ca, hay) in o.items():
            res[x] = f = {"alarma": x, "reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "terminan_ganando": r2((ca > 1).mean() * 100), "saltan": r2(hay.mean() * 100),
                 "contra_hoy": [r2((ro - y[0]).mean() * 100), A.rango((ro - y[0]) * 100, s, R)], "contra_hoy_quieta": [r2((ca - y[1]).mean() * 100), A.rango((ca - y[1]) * 100, s, R)],
                 "contra_hoy_solo_las_que_llegan": r2((ro - y[0])[lle].mean() * 100)}
            print("@@", nom, HP, json.dumps(f), flush=True)
        out[HP] = res
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); tortugas("CEDEARS_2002_2016", P, spy, hasta="2016-12-27"); supertrend("CEDEARS_2002_2016", P, spy, hasta="2016-07")
    t1 = tortugas("EXAMEN_CEDEARS", P, spy, desde="2016-12-27"); s1 = supertrend("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); t2 = tortugas("EXAMEN_SP", P, spy); s2 = supertrend("EXAMEN_SP", P, spy)
    print("@@ VARA TORTUGAS", {k: [t1[k]["pasa"], t2[k]["pasa"]] for k in t1 if k in t2}, flush=True)
    print("@@ VARA SUPERTREND", {h: {x: [z[h][x]["contra_hoy"][1][0] > 0 for z in (s1, s2)] for x in ("ST3", "ST8", "ST3_SOLA", "ST8_SOLA")} for h in (60, 120)}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); tortugas("ARGENTINAS", P, fe); supertrend("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
