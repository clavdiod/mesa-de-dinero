"""29/12/2026 (Clau, por un plan de swing trading de un tweet): vender un tercio con +15%, y vender o achicar antes del balance.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, SEC, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.
La tercera idea (alarma al precio de compra desde +5%) ya se midió el 27/12: COMPRA_5 en no_mover_alarma.md. No se repite.

Definido ANTES de mirar resultados; no se ajusta. Todo se compara contra HOY sobre las MISMAS compras.
Casos: compra cualquiera arriba de su media de 200, una por papel cada 30 ruedas (días 15 y 45 del ciclo; las pruebas anteriores usaron 0 y 30). Se siguen
  60 ruedas (120 informa). Se decide con el cierre y se vende en la apertura siguiente (argentinas: al cierre siguiente). Comisión 1,2% ida y vuelta.
HOY = tope 8% abajo; desde +5%, la mitad de lo mejor ganado; al llegar a +12%, 20% debajo del máximo, nunca debajo de la compra ni de la alarma puesta.
"reinvierte" = lo vendido pasa al promedio del grupo, con costo. "quieta" = queda en efectivo al 0%.
A) TERCIO_15: igual que HOY, y vende un tercio al primer cierre con +15%. Informan: TERCIO_10, MITAD_15, TODO_15 y
   TWEET (un tercio con +15% y el resto al primer cierre debajo de la media de 10).
B) Fecha del balance: 8-K punto 2.02 de la SEC (desde fines de 2004). D = día del hecho informado (si se presentó hasta 5 días después; si no, el de presentación).
   Se vende al CIERRE de la rueda anterior a D (la fecha se conoce de antes): vale salga antes de abrir o después de cerrar. Primer balance de cada tenencia,
   si HOY todavía no había vendido. BAL_TODO vende todo; BAL_MITAD la mitad; BAL_TWEET la mitad si gana 15% o más, y si no todo.
   CONTROL: la misma regla con fechas falsas (las de los balances corridas 31 ruedas, a mitad del trimestre): dice si importa el balance o solo vender.
   (Corregido con datos inventados, antes de la corrida real: vender 10 ruedas antes solo miraba papeles que habían aguantado hasta el balance.)
Vara, para TERCIO_15 y para cada BAL_, a 60 ruedas y en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs):
  GANA = contra HOY reinvirtiendo, rango 95% (por semestres) entero sobre cero.
  CUIDA = en los casos donde la regla actúa, el peor 5% reinvirtiendo mejora 2 puntos o más, y en promedio no cuesta más de 0,25 puntos.
Límites: solo papeles que hoy existen; las extranjeras que no presentan 8-K no entran en B; sin votos ni noticias; salta sola, y en la mesa es una sugerencia."""
import csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2
dice = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


def fechas_balance(tks):
    """{papel: [día del balance]} con los 8-K punto 2.02."""
    from mesa.agentes import fundamentos as FU
    from mesa.datos import gratis
    ck = FU._ciks()
    def pide(u):
        for i in range(4):
            try:
                r = gratis._S.get(u, headers=FU.H, timeout=60); time.sleep(.4)
                if r.status_code == 200: return r.json()
            except Exception: pass
            time.sleep(2 * (i + 1))
        return None
    def una(t):
        c = ck.get(t.replace(".", "-")) or ck.get(t.replace("BRKB", "BRK-B")); f = []; fallas = 0
        if not c: return t, None, 0
        for n in [c] + FU.NUMERO_ANTERIOR.get(c, []):
            j = pide(f"https://data.sec.gov/submissions/CIK{n}.json")
            if not j: fallas += 1; continue
            partes = [j["filings"]["recent"]]
            viejos = sorted([x for x in j["filings"].get("files", []) if x.get("filingTo", "9") >= "2004-08"], key=lambda x: x["filingTo"], reverse=True)
            for x in viejos[:15]:
                y = pide("https://data.sec.gov/submissions/" + x["name"])
                if y: partes.append(y)
                else: fallas += 1
            for p in partes:
                for fo, it, fd, rd in zip(p["form"], p["items"], p["filingDate"], p["reportDate"]):
                    if fo != "8-K" or "2.02" not in (it or ""): continue
                    ok = rd and 0 <= (pd.Timestamp(fd) - pd.Timestamp(rd)).days <= 5
                    f.append(rd if ok else fd)
        out = []
        for x in sorted(set(f)):
            if not out or (pd.Timestamp(x) - pd.Timestamp(out[-1])).days > 7: out.append(x)
        return t, out, fallas
    with ThreadPoolExecutor(3) as ex: rs = list(ex.map(una, tks))
    b = {t: f for t, f, _ in rs if f}
    dice("SEC", {"papeles": len(tks), "con_balances": len(b), "sin_numero": sum(f is None for _, f, _ in rs), "pedidos_fallados": sum(x for *_, x in rs), "balances": sum(map(len, b.values())),
                 "por_anio_mediana": r2(np.median([len(f) / max(1, (pd.Timestamp(f[-1]) - pd.Timestamp(f[0])).days / 365) for f in b.values() if len(f) > 8] or [0]))})
    return b


def ruedas_balance(bal, tks, fe):
    """Matriz de fechas x papeles: True en la rueda ANTERIOR al día del balance."""
    M = np.zeros((len(fe), len(tks)), bool); fe = np.array(fe)
    for j, t in enumerate(tks):
        for f in bal.get(t, []):
            i = np.searchsorted(fe, f) - 1
            if 0 <= i < len(fe) - 1: M[i, j] = True
    return M


def entorno(nom, P, G, M, s, a):
    """Qué hace el papel (contra el grupo) del cierre anterior al balance al cierre siguiente, si venía arriba de su media de 200; y 2 ruedas comunes."""
    C = P["C"]; g = np.exp(G); R = np.random.default_rng(1)
    with np.errstate(all="ignore"):
        X = np.full_like(C, np.nan); X[:-2] = (C[2:] / C[:-2] - (g[2:] / g[:-2])[:, None]) * 100
        up = (C > rol(C, 200, "mean")) & np.isfinite(X) & (P["V"] > 0)
    up[:a] = False; cerca = pd.DataFrame(M.astype(float)).rolling(11, center=True, min_periods=1).max().to_numpy() > 0; con = M.any(0)
    for k, m in (("balance", up & M), ("comunes", up & ~cerca & con)):
        d, _ = np.nonzero(m); x = X[m]
        if len(x) < 40: continue
        f = {"n": len(x), "promedio": r2(x.mean()), "peor5_desde": r2(np.percentile(x, 5)), "caen_10_o_mas_pct": r2((x <= -10).mean() * 100), "suben_10_o_mas_pct": r2((x >= 10).mean() * 100)}
        if k == "balance": f["rango"] = A.rango(x, s[d], R)
        dice(nom, "entorno", k, f)


def medir(nom, P, fe, M=None, desde="0"):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; T, N = C.shape; R = np.random.default_rng(20261229); out = {}
    with np.errstate(all="ignore"):
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
        S = (C > rol(C, 200, "mean")) & ((np.arange(T)[:, None] + np.arange(N) * 7) % 30 == 15) & np.isfinite(PP.futuro(P, 20))
    a = max(201, int(np.searchsorted(fe, desde))); S[:a] = False; S[T - 123:] = False; d, j = np.nonzero(S); I = np.exp(G); S10 = rol(C, 10, "mean")
    sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    if M is not None: entorno(nom, P, G, M, sem, a)
    if len(d) < 60: dice(nom, "pocos", len(d)); return out
    s = sem[d]; b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); jj = j[:, None]
    for HP in (60, 120):
        k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, jj]; fin = C[d + HP, j] / b; K = len(k)
        m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
        v = np.where(m >= B * 1.05, B + (m - B) / 2, B * .92); si = c >= B * 1.12 * .99
        toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), K - 1)
        v = np.where(toco, np.maximum(np.maximum(B, v[n, q][:, None]), m * .8), v); h = c <= v; hay = h.any(1)
        e = np.where(hay, d + 1 + h.argmax(1) + 1, d + HP); p = np.where(hay, en[np.minimum(e, T - 1), j] / b, fin); If = I[d + HP]
        ro = np.where(hay, p * (1 - COSTO / 100) * If / I[e], fin); ca = np.where(hay, p * (1 - COSTO / 200), fin)
        def parte(fr, x, precio, act, base=(ro, ca)):
            """Vende la parte fr en la rueda x (si act); el resto sigue como base."""
            x = np.where(act, x, 0); y = precio[x, j] / b; r = y * (1 - COSTO / 100) * If / I[x]; w = y * (1 - COSTO / 200)
            return np.where(act, fr * r + (1 - fr) * base[0], base[0]), np.where(act, fr * w + (1 - fr) * base[1], base[1]), act
        def llega(g):
            z = c >= B * (1 + g); i = np.where(z.any(1), z.argmax(1), K - 1); x = d + 1 + i + 1; return i, x, z.any(1) & (x < e)
        o = {}; i15, x15, a15 = llega(.15); _, x10, a10 = llega(.10)
        o["TERCIO_15"] = parte(1 / 3, x15, en, a15); o["TERCIO_10"] = parte(1 / 3, x10, en, a10); o["MITAD_15"] = parte(.5, x15, en, a15); o["TODO_15"] = parte(1., x15, en, a15)
        z = (c < S10[t, jj]) & (np.arange(K) > i15[:, None]); xs = d + 1 + np.where(z.any(1), z.argmax(1), K - 1) + 1; resto = parte(1., xs, en, a15 & z.any(1) & (xs < e))
        o["TWEET"] = parte(1 / 3, x15, en, a15, resto[:2])
        if M is not None:
            w = M[t, jj] & (k >= 2) & (t < e[:, None]); ab = w.any(1); xb = d + 1 + w.argmax(1); gana = C[np.where(ab, xb, 0), j] / b - 1
            o["BAL_TODO"] = parte(1., xb, C, ab); o["BAL_MITAD"] = parte(.5, xb, C, ab)
            u = parte(np.where(gana >= .15, .5, 1.), xb, C, ab); o["BAL_TWEET"] = u
        dice(nom, {"ruedas": HP, "n": len(d), "papeles": len(set(j)), "desde": fe[d.min()], "hasta": fe[d.max()], "HOY_reinvierte": r2(ro.mean() * 100 - 100), "HOY_quieta": r2(ca.mean() * 100 - 100), "HOY_terminan_ganando": r2((ca > 1).mean() * 100)})
        def ficha(rr, cc, act, base=(ro, ca)):
            x, y = (rr - base[0]) * 100, (cc - base[1]) * 100
            return {"actua_en": int(act.sum()), "actua_pct": r2(act.mean() * 100), "contra_hoy": [r2(x.mean()), A.rango(x, s, R)], "contra_hoy_quieta": [r2(y.mean()), A.rango(y, s, R)],
                    "donde_actua": {"dif": [r2(x[act].mean()), A.rango(x[act], s[act], R)], "dif_quieta": r2(y[act].mean()), "reinvierte": r2(rr[act].mean() * 100 - 100), "hoy": r2(base[0][act].mean() * 100 - 100),
                                    "peor5": r2(A.peor(rr[act]) * 100 - 100), "peor5_hoy": r2(A.peor(base[0][act]) * 100 - 100), "le_gana_a_hoy_pct": r2((x[act] > 0).mean() * 100)}}
        res = {}
        for q_, (rr, cc, act) in o.items():
            if act.sum() < 40: dice(nom, HP, q_, {"pocos": int(act.sum())}); continue
            f = ficha(rr, cc, act); g = f["donde_actua"]
            f["GANA"] = bool(f["contra_hoy"][1][0] > 0); f["CUIDA"] = bool(g["peor5"] - g["peor5_hoy"] >= 2 and g["dif"][0] >= -.25); res[q_] = f; dice(nom, HP, q_, f)
        if M is not None and ab.sum() >= 40:
            F = np.zeros_like(M); F[31:] = M[:-31]; w = F[t, jj] & (k >= 2) & (t < e[:, None]); af = w.any(1); con = parte(1., d + 1 + w.argmax(1), C, af)
            u, v0 = (o["BAL_TODO"][0] - ro) * 100, (con[0] - ro) * 100; us = np.unique(s); z = np.searchsorted(us, s); bc = lambda y, q_: np.bincount(z[q_], y[q_], len(us))
            su, nu, sv, nv = bc(u, ab), bc(u * 0 + 1, ab), bc(v0, af), bc(v0 * 0 + 1, af); kk = R.integers(0, len(us), (4000, len(us)))
            with np.errstate(all="ignore"): dd = su[kk].sum(1) / nu[kk].sum(1) - sv[kk].sum(1) / nv[kk].sum(1)
            dice(nom, HP, "CONTROL", {"n_balance_y_falsas": [int(ab.sum()), int(af.sum())], "vender_antes_del_balance": r2(u[ab].mean()), "vender_en_fechas_falsas": r2(v0[af].mean()), "diferencia": [r2(u[ab].mean() - v0[af].mean()), [r2(q_) for q_ in np.nanpercentile(dd, [2.5, 97.5])]],
                                      "mejora_peor5_balance": r2((A.peor(o["BAL_TODO"][0][ab]) - A.peor(ro[ab])) * 100), "mejora_peor5_falsas": r2((A.peor(con[0][af]) - A.peor(ro[af])) * 100)})
            for et, z in (("ganando 15% o más", gana >= .15), ("ganando 0 a 15%", (gana >= 0) & (gana < .15)), ("perdiendo", gana < 0)):
                z = z & ab
                if z.sum() >= 40: x = (o["BAL_TODO"][0] - ro)[z] * 100; dice(nom, HP, "BAL_TODO " + et, {"n": int(z.sum()), "dif": [r2(x.mean()), A.rango(x, s[z], R)]})
        out[HP] = res
    return out


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, tks = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("CEDEARS", P, spy, ruedas_balance(fechas_balance(tks), tks, spy), desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, tks = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("SP500", P, spy, ruedas_balance(fechas_balance(tks), tks, spy))
    dice("VARA", {k: {v: [x[60].get(k, {}).get(v), y[60].get(k, {}).get(v)] for v in ("GANA", "CUIDA")} for k in ("TERCIO_15", "BAL_TODO", "BAL_MITAD", "BAL_TWEET")})
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
