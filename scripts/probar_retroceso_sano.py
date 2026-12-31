"""31/12/2026 (tweet de @SRxTrades que pasó Clau): lista para comprar retrocesos: papel fuerte, en un lugar clave, que baja tranquilo y con confirmación.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Ya estaba probado y descartado comprar el retroceso a las medias (9/21, banda 21/55). Lo nuevo es CÓMO baja y la confirmación. El tweet no da números: versión
propia, fijada ANTES de mirar resultados; no se ajusta. Velas diarias.
  FUERTE = el máximo de 40 ruedas quedó 20% o más arriba del mínimo de las 60 ruedas previas a ese máximo; cierra arriba de la media de 200; EMA21 > EMA50.
  RETROCESO = ese máximo fue hace 3 a 15 ruedas y el cierre está 2% a 20% abajo.
  LUGAR = en las últimas 3 ruedas el mínimo tocó (a 0,5%) la EMA de 8, 21 o 50, o un hueco de suba de 2% o más de las últimas 60 ruedas.
  SANO = volumen medio de la bajada 0,8 veces o menos el de las 20 ruedas previas al máximo; recorrido diario de las últimas 3 ruedas menor que el de esas 20; y ningún
    día cayó 2 ATR o más.   FEO = algún día cayó 2 ATR o más con 1,5 veces el volumen, o el volumen de la bajada es 1,2 veces o más el previo.
  CONFIRMA = perfora el mínimo de las 5 ruedas previas y cierra arriba de él y de la apertura (undercut & rally), o cierra arriba del máximo de ayer.
    Lo segundo reemplaza a la vela verde de 30 minutos: no hay historia larga gratis de 30 minutos, así que ESA parte no se prueba tal cual.
Se compra en la apertura siguiente (argentinas, al cierre siguiente). Un caso por papel cada 20 ruedas. Comisión 1,2%.
PRINCIPAL: LISTA COMPLETA = fuerte + retroceso + lugar + sano + confirma. Medida: 20 ruedas contra el promedio de todos los papeles ese día (60 informa).
VARA COMPRA, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002): después de la comisión le gana al grupo, con el rango 95% (por
  semestres) sobre cero, y también en el 30% final.
VARA FILTRO (¿sirve para elegir entre retrocesos?), en los DOS: SANO menos FEO, sin comisión, con el rango 95% sobre cero.
Informan: cada paso por separado; contra otros papeles FUERTES del mismo día; dos o más apoyos juntos; con las alarmas de hoy de la mesa a 60 ruedas; S&P 400 y argentinas.
Testigo: "tramposa" (mira el futuro) tiene que pasar.   Límite: solo papeles que hoy existen.
"""
import io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def lista(url):
    from mesa.datos.gratis import _S
    tx = _S.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (prueba personal)"}).text
    for t in pd.read_html(io.StringIO(tx)):
        c = [x for x in t.columns if str(x).strip().lower() in ("symbol", "ticker symbol", "ticker")]
        if c and len(t) > 300: return sorted({str(x).strip().upper() for x in t[c[0]]})
    raise SystemExit("sin lista: " + url)


def senales(P):
    O, H, L, C, V = (P[k] for k in "OHLCV"); ema = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy(); pc = atras(C, 1)
    with np.errstate(all="ignore"):
        tr = np.fmax(H, pc) - np.fmin(L, pc); atr = atras(rol(tr, 20, "mean"), 1); trp = tr / C; e8, e21, e50 = ema(8), ema(21), ema(50); mx = rol(H, 40, "max"); mn60 = rol(L, 60, "min")
        cae = (pc - C) / atr >= 2; v20 = rol(V, 20, "mean"); t20 = rol(trp, 20, "mean"); duro = cae & (V >= 1.5 * atras(v20, 1))
        tend = (C > rol(C, 200, "mean")) & (e21 > e50)
        # hueco de suba: el piso del hueco es el máximo del día anterior
        g = np.where(L >= 1.02 * atras(H, 1), atras(H, 1), np.nan); techo = np.where(np.isfinite(g), L, np.nan); g60 = pd.DataFrame(g).ffill(limit=60).to_numpy(); t60 = pd.DataFrame(techo).ffill(limit=60).to_numpy()
        toca = lambda m: rol((L <= m * 1.005).astype(float), 3, "max") > 0
        hueco = toca(t60) & (C >= g60) & np.isfinite(g60) & (C < mx); lugares = np.stack([toca(e8), toca(e21), toca(e50) & (C >= e50 * .97), hueco]); lugar = lugares.any(0)
        # apoyos juntos: EMA21, EMA50, hueco o techo viejo (máximo de 60 ruedas de hace 20) a 1,5% del mínimo de 3 ruedas
        m3 = rol(L, 3, "min"); viejo = atras(rol(H, 60, "max"), 20); juntos = sum((np.abs(m3 / x - 1) <= .015).astype(int) for x in (e21, e50, t60, viejo)) >= 2
        sig = np.zeros(C.shape, bool); fuerte, sano, feo = sig.copy(), sig.copy(), sig.copy(); cv, ct = (np.nancumsum(x, axis=0) for x in (V, trp)); libre = np.ones(C.shape, bool); algo, golpe = np.zeros(C.shape), np.zeros(C.shape)
        t3 = rol(trp, 3, "mean")
        for d in range(16):
            es = libre & ((atras(H, d) if d else H) == mx); libre &= ~es
            if d: algo += atras(cae.astype(float), d - 1) if d > 1 else cae; golpe += atras(duro.astype(float), d - 1) if d > 1 else duro
            if d < 3: continue
            f = es & tend & (atras(H, d) / atras(mn60, d) >= 1.2) & (C <= .98 * mx) & (C >= .80 * mx); vb = (cv - atras(cv, d)) / d / atras(v20, d)
            fuerte |= f; sano |= f & (vb <= .8) & (t3 < atras(t20, d)) & (np.nan_to_num(algo) == 0); feo |= f & ((np.nan_to_num(golpe) > 0) | (vb >= 1.2))
        m5 = atras(rol(L, 5, "min"), 1); conf = ((L < m5) & (C > m5) & (C > O)) | (C > atras(H, 1))
    r = fuerte & lugar
    S = {"LISTA COMPLETA": r & sano & conf, "sano sin confirmar": r & sano, "feo": r & feo, "feo con confirmación": r & feo & conf, "retroceso a un lugar": r, "retroceso con confirmación": r & conf, "completa con dos apoyos": r & sano & conf & juntos}
    for x in S.values(): x[:260] = False
    return S, fuerte


def alarmas(P, d, j, HP=60):
    """La mesa hoy: tope 8%, mitad de lo ganado desde +5%, y desde +12% 20% debajo del máximo, nunca debajo de la compra. Devuelve neto % y ruedas."""
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); k = np.arange(1, HP - 1); t = d[:, None] + k; jj = j[:, None]; c = C[t, jj]
    m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)]); mitad = np.where(m >= B * 1.05, B + (m - B) / 2, np.broadcast_to(B * .92, m.shape))
    si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1); piso = np.maximum(B, mitad[n, q][:, None])
    h = c <= np.where(toco, np.maximum(piso, m * .8), mitad); hay = h.any(1); e = np.where(hay, d + 2 + h.argmax(1), d + HP); p = np.where(hay, en[np.minimum(e, len(C) - 1), j], C[d + HP, j]) / b
    return (p - 1) * 100 - COSTO, e


def medir(nom, P, fe, desde="0", hasta="9"):
    S, fuerte = senales(P); C = P["C"]; R = np.random.default_rng(20261231); a, z = max(260, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}
    F = {h: PP.futuro(P, h) for h in (20, 60)}
    with np.errstate(all="ignore"):
        G = {h: F[h] - np.nanmean(F[h], axis=1)[:, None] for h in F}; Z = np.where(fuerte, F[20], np.nan); GF = F[20] - np.nanmean(Z, axis=1)[:, None]
        I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    S["tramposa"] = S["retroceso a un lugar"] & (np.nan_to_num(G[20]) > 0); dice(nom, {"papeles": C.shape[1], "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z], "normal_20": r2(np.nanmean(F[20][a:z]))}); D = {}
    for k, s in S.items():
        s = s.copy(); s[:a] = False; s[z:] = False; f = {"regla": k}
        for h in (20, 60):
            d, j = PP.unicas(s, F[h], 20)
            if len(d) < 30: f[f"a{h}"] = {"pocos": len(d)}; continue
            y, u = F[h][d, j], G[h][d, j]; fi = d >= corte
            f[f"a{h}"] = {"n": len(d), "neto": r2(y.mean() - COSTO), "suben": r2((y > 0).mean() * 100), "contra_grupo_sin_comision": [r2(u.mean()), A.rango(u, sem[d], R)], "contra_grupo_neto": [r2(u.mean() - COSTO), A.rango(u - COSTO, sem[d], R)], "final_neto": [int(fi.sum()), r2(u[fi].mean() - COSTO) if fi.any() else None]}
            if h == 20:
                D[k] = (d, u); w = GF[d, j]; m = np.isfinite(w); f["contra_otros_fuertes_sin_comision"] = [r2(w[m].mean()), A.rango(w[m], sem[d][m], R)]
            elif k in ("LISTA COMPLETA", "feo", "retroceso a un lugar"):
                x, e = alarmas(P, d, j); g = x - (np.exp(I[np.minimum(e, len(I) - 1)] - I[d]) - 1) * 100; f["con_alarmas_de_hoy"] = {"neto": r2(x.mean()), "ganan": r2((x > 0).mean() * 100), "contra_grupo": [r2(g.mean()), A.rango(g, sem[d], R)]}
        q = f.get("a20", {}); f["pasa"] = bool("n" in q and q["contra_grupo_neto"][1][0] > 0 and (q["final_neto"][1] or 0) > 0); res[k] = f; dice(nom, f)
    for x, y in (("sano sin confirmar", "feo"), ("LISTA COMPLETA", "feo con confirmación"), ("retroceso con confirmación", "retroceso a un lugar")):
        if x in D and y in D:
            (d1, u1), (d2, u2) = D[x], D[y]; us = np.unique(sem[np.r_[d1, d2]]); s = [np.array([[u[sem[d] == q].sum(), (sem[d] == q).sum()] for q in us]) for d, u in ((d1, u1), (d2, u2))]; K = R.integers(0, len(us), (4000, len(us)))
            with np.errstate(all="ignore"): v = s[0][K, 0].sum(1) / s[0][K, 1].sum(1) - s[1][K, 0].sum(1) / s[1][K, 1].sum(1)
            res[x + " - " + y] = q = [r2(u1.mean() - u2.mean()), [r2(p) for p in np.nanpercentile(v, [2.5, 97.5])]]; dice(nom, {"diferencia": x + " menos " + y, "puntos": q})
    return res


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 320}, spy)[0]
    P = pan(ced); medir("CEDEARS_2002_2016", P, spy, hasta="2016-11"); c = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"}), spy); medir("SP400", pan(set(g4) - set(g5) - set(ced)), spy)
    print("@@ VARA COMPRA", {k: [c[k]["pasa"], s[k]["pasa"]] for k in c if " - " not in k}, flush=True); k = "sano sin confirmar - feo"
    print("@@ VARA FILTRO", [bool(x.get(k) and x[k][1][0] > 0) for x in (c, s)], flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
