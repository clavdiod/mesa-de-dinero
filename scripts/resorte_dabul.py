"""01/01/2027 (Clau: "buscá un algoritmo propio para complementar la Teoría Dabul, para predecir subas y bajas"). DABUL 2. SOLO PRUEBA. NO mezclar en main.
Fuentes públicas (Yahoo, data912, Wikipedia, ArgentinaDatos): sin IOL, IA, secretos, base de la mesa ni cartera. Definido ANTES de mirar; no se ajusta.

Punto de partida: las 26 pistas de la v1 avisan de verdad pero dejan ~1 punto a 60 ruedas y la comisión es 1,2. Más dibujos no suman (20 medidas nuevas, ninguna). Lo que NO se probó:
  RESORTE    lo que el papel se movió DESCONTANDO lo que explican el mercado y sus pares. Cada 20 ruedas, con las 250 anteriores, se sacan los 5 movimientos comunes (componentes
             principales; 1 si hay menos de 100 papeles) y cuánto responde cada papel; en las 20 siguientes se mide lo que sobra, en desvíos propios. Nunca usa datos posteriores.
  MOMENTO    TENSION = la diferencia entre papeles (desvío de sus subas de 20 ruedas) está en el 20% más alto de las últimas 1000 ruedas | CALMA = en la mitad más baja | SIEMPRE.
  PLAZO      60, 120 y 250 ruedas: la comisión se paga una vez.
5 SEÑALES: resorte20 y resorte60 (lo que sobra, para abajo) | impulso (lo que sobra de 250 ruedas, sin las últimas 20) | combo (impulso alto + resorte20) | empuje (lo que sobra de 60 ruedas pesado por el volumen).
SUBA = 10% más alto del día; BAJA = 10% más bajo. Siempre contra papeles IGUAL DE NERVIOSOS el mismo día (5 grupos por desvío de 250). Neto = con 1,2%.
ESCUELA: los 176 CEDEARs con los que aprendió la v1, 2003 a 2018. 5 señales x 3 momentos x 3 plazos x 2 puntas = 90 pruebas. Van al examen, como mucho, las 3 mejores por punta con ventaja neta a favor y t de 3 o más
  (bloques de semestre a 60 ruedas, de año a 120 y 250).
FIJAS, van directo al examen: la v1 congelada y el MODELO 2 (26 pistas + 5 señales + 3 datos del momento; aprende el puesto a 60 y a 120 con la misma escuela), cada uno SIEMPRE y en TENSION, a 60 y 120: 8 pruebas.
EXAMEN con grupos que la Teoría Dabul NUNCA vio: S&P 400 (medianas), S&P 600 (chicas), ambos fuera de CEDEARs, y EUROPA (FTSE 100, DAX, CAC 40; en su moneda, compra al cierre siguiente).
VARA: ventaja NETA a favor en los tres y, juntos, rango 99% por bloques que no toca cero. ARGENTINAS: informa.
TRAMPA CONOCIDA: solo hay papeles que hoy existen. Comprar caídos queda favorecido, porque los que quebraron no están. Se informa AGUANTE = de cada 100 compras, cuántas tendrían que haber ido a cero para borrar la ventaja,
  y los años 2019-2026 aparte (ahí faltan menos). Testigo: un puntaje al azar.
"""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import teoria_dabul as TD
from probar_permutacion import atras, rol

COM, HS, MOM = 1.2, (60, 120, 250), ("siempre", "tension", "calma")
SEN = ("resorte20", "resorte60", "impulso", "combo", "empuje")
r2 = lambda x: round(float(x), 2)


def dice(_t, **k): print("@@", _t, json.dumps(k, ensure_ascii=False, default=lambda x: x.item() if hasattr(x, "item") else str(x)), flush=True)


def puesto(X, ok):
    return pd.DataFrame(np.where(ok, X, np.nan)).rank(axis=1, pct=True).to_numpy()


def sobra(C):
    """Lo que se movió cada papel descontando los movimientos comunes, en desvíos propios. Todo lo del bloque se calcula con las 250 ruedas anteriores."""
    with np.errstate(all="ignore"): r = np.clip(np.log(C / atras(C, 1)), -.4, .4)
    T, N = r.shape; out = np.full((T, N), np.nan); prop = np.full((T, N), np.nan)
    for a in range(251, T, 20):
        w = r[a - 250:a]; j = np.flatnonzero((np.isfinite(w).sum(0) >= 245) & (np.nanstd(w, axis=0) > 1e-4) & ((w != 0).sum(0) >= 150))
        if len(j) < 15: continue
        w = np.nan_to_num(w[:, j]); m, s = w.mean(0), w.std(0); Z = (w - m) / s; k = 5 if len(j) >= 100 else 1
        V = np.linalg.svd(np.clip(Z, -5, 5), full_matrices=False)[2][:k].T; F = Z @ V; B = np.linalg.lstsq(F, Z, rcond=None)[0]; e = Z - F @ B; se = np.maximum(e.std(0), .1)
        b = slice(a, min(T, a + 20)); x = r[b][:, j]; z = (np.nan_to_num(x) - m * np.isfinite(x)) / s; g = (z - (z @ V) @ B) / se
        out[np.ix_(np.arange(b.start, b.stop), j)] = np.clip(np.where(np.isfinite(x), g, 0), -8, 8); prop[np.ix_(np.arange(b.start, b.stop), j)] = e.var(0)
    return out, prop


def senales(P):
    C, V = P["C"], P["V"]; e, prop = sobra(C); s = lambda x, n: rol(x, n, "sum")
    with np.errstate(all="ignore"):
        rel = np.clip(np.log((V + 1) / (atras(rol(V, 60, "mean"), 1) + 1)), -2, 2); a20 = s(e, 20); imp = atras(s(e, 230), 20)
        S = {"resorte20": -a20, "resorte60": -s(e, 60), "impulso": imp, "empuje": s(e * np.maximum(rel, 0), 60)}; ok = np.isfinite(a20) & np.isfinite(imp); S["combo"] = puesto(imp, ok) + puesto(-a20, ok)
        f20 = np.log(C / atras(C, 20)); n = np.isfinite(f20).sum(1); dis = np.where(n >= 15, np.nanstd(np.clip(f20, -1, 1), axis=1), np.nan); ser = pd.Series(dis)
        q8, q5 = ser.rolling(1000, min_periods=500).quantile(.8).to_numpy(), ser.rolling(1000, min_periods=500).median().to_numpy(); med = np.nanmean(np.clip(np.log(C / atras(C, 1)), -.4, .4), axis=1)
        vi = pd.Series(med).rolling(20).std(); M = {"tension": dis > q8, "calma": dis < q5, "siempre": np.isfinite(q8)}
        ex = {"diferencia entre papeles": np.repeat((dis / q5)[:, None], C.shape[1], 1), "nervios del promedio": np.repeat((vi / vi.rolling(1000, min_periods=500).median()).to_numpy()[:, None], C.shape[1], 1), "parte propia": prop}
    return S, M, ex, med


def nerviosos(R, C, ok, puestos=False):
    """Rendimiento menos el de los papeles igual de nerviosos ese día."""
    with np.errstate(all="ignore"): s1 = rol(np.log(C / atras(C, 1)), 250, "std")
    ok = ok & np.isfinite(R) & np.isfinite(s1); n = 5 if np.median(ok.sum(1)[ok.sum(1) > 0]) >= 60 else 2; g = np.where(ok, np.ceil(puesto(s1, ok) * n), 0); U = np.full(R.shape, np.nan)
    for q in range(1, n + 1):
        Z = np.where(g == q, R, np.nan); k = (g == q).sum(1)[:, None]
        with np.errstate(all="ignore"): v = pd.DataFrame(Z).rank(axis=1, pct=True).to_numpy() if puestos else Z - np.nanmean(Z, axis=1)[:, None]
        U = np.where((g == q) & (k >= 5), v, U)
    return U


def bloques(fe, h): return np.array([int(f[:4]) * (1 if h > 60 else 2) + (0 if h > 60 else int(f[5:7]) > 6) for f in fe])


def sumas(b, x):
    u, i = np.unique(b, return_inverse=True); return np.bincount(i, x), np.bincount(i)


def t_(b, x): a, n = sumas(b, x); m = x.mean(); s = np.sqrt(((a - m * n) ** 2).sum() * len(n) / max(len(n) - 1, 1)) / len(x); return m / s if s > 0 else 0


def rango99(b, x, R, n=5000):
    a, k = sumas(b, x); i = R.integers(0, len(a), (n, len(a))); return [r2(z) for z in np.percentile(a[i].sum(1) / k[i].sum(1), [.5, 99.5])]


class Mesa:
    def __init__(s, P, fe, desde, hasta="9", cols=None):
        s.P, s.fe = P, np.array(fe); s.S, s.M, s.ex, s.med = senales(P); s.ok = np.logical_and.reduce([np.isfinite(v) for v in s.S.values()]) & ((s.fe >= desde) & (s.fe < hasta))[:, None]
        if cols is not None: s.ok &= cols[None]
        s.R = {h: PP.futuro(P, h) for h in HS}; s.U = {h: nerviosos(s.R[h], P["C"], s.ok) for h in HS}; s.S["testigo"] = np.random.default_rng(99).random(s.ok.shape)

    def casos(s, punt, mom, h, punta):
        """(bloque, ventaja contra igual de nerviosos, rendimiento, fecha): una por papel hasta que vence."""
        ok = s.ok & np.isfinite(punt); rk = puesto(punt, ok); q = (rk > .9 if punta == "suba" else rk <= .1) & s.M[mom][:, None]; d, j = PP.unicas(q & np.isfinite(s.U[h]), s.R[h], h); return bloques(s.fe[d], h), s.U[h][d, j], s.R[h][d, j], s.fe[d]


def ficha(c, punta, R):
    b, u, r, f = c
    if len(u) < 60 or len(np.unique(b)) < 4: return {"casos": len(u), "pocos": True}
    n = u - COM if punta == "suba" else -u - COM; rec = f >= "2019"; o = np.sort(n); m = {"casos": len(u), "bloques": len(np.unique(b)), "rinde": r2(r.mean()), "ventaja_sin": r2(u.mean()), "neta": r2(n.mean()), "rango99": rango99(b, n, R), "t": r2(t_(b, n)), "mediana_sin": r2(np.median(u)), "acierta_pct": r2((n + COM > 0).mean() * 100),
        "sin_el_2pct_mejor": r2(o[: int(len(o) * .98)].mean()), "desde_2019": [int(rec.sum()), r2(n[rec].mean()) if rec.sum() > 20 else None], "antes": r2(n[~rec].mean()) if (~rec).sum() > 20 else None}
    if punta == "suba": m["aguante_de_100"] = r2(n.mean() / (100 + r.mean()) * 100)
    return m


def tabla(D, pist, d, j): return np.column_stack([v[d, j] for v in (*pist.values(), *(D.S[k] for k in SEN), *D.ex.values())]).astype(np.float32)


def pist_ok(D, ind): p = {k: v.astype(np.float32) for k, v in TD.pistas(D.P, ind).items()}; return p, np.logical_and.reduce([np.isfinite(v) for v in p.values()])


def correr(G, escuela, arg=None):
    """G: {nombre: (panel, fechas, índice, entrada)}; 'escuela' va primero."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    R = np.random.default_rng(20270101); P, tk, fe, ind = G["ESCUELA"]; PP.OPC.update(entrada="O", monto=0.0); cols = np.isin(tk, escuela)
    D = Mesa(P, fe, "2003", "2019", cols); dice("ESCUELA", papeles=int(D.ok.any(0).sum()), dias_de_tension_pct=r2(D.M["tension"][D.ok.any(1)].mean() * 100)); lis = []
    for s in (*SEN, "testigo"):
        for mo in MOM:
            for h in HS:
                for pu in ("suba", "baja"):
                    f = ficha(D.casos(D.S[s], mo, h, pu), pu, R)
                    if not f.get("pocos"): lis.append((s, mo, h, pu, f))
    lis.sort(key=lambda x: -x[4]["t"]); dice("ESCUELA_TODAS", tabla=[[s, mo, h, pu, f["casos"], f["ventaja_sin"], f["neta"], f["t"]] for s, mo, h, pu, f in lis]); fin = [x[:4] for pu in ("suba", "baja") for x in [y for y in lis if y[3] == pu and y[0] != "testigo" and y[4]["neta"] > 0 and y[4]["t"] >= 3][:3]]; dice("VAN_AL_EXAMEN", finalistas=fin)
    pi, po = pist_ok(D, ind); cinco = (np.arange(len(fe)) % 5 == 0)[:, None]; kw = dict(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, early_stopping=False, random_state=1); X1 = lambda p, d, j: np.column_stack([v[d, j] for v in p.values()]).astype(np.float32)
    E = TD.etapas(P["C"])["suba"]; fa = np.array(fe); m1 = po & np.isfinite(E) & cinco & cols[None] & ((fa >= "2003") & (fa < "2018-12"))[:, None]; d, j = np.nonzero(m1); v1 = HistGradientBoostingClassifier(**kw).fit(X1(pi, d, j), E[d, j]); mod = {}
    for h in (60, 120):
        Y = nerviosos(D.R[h], P["C"], D.ok, True); d, j = np.nonzero(D.ok & po & cinco & np.isfinite(Y)); mod[h] = HistGradientBoostingRegressor(**kw).fit(tabla(D, pi, d, j), Y[d, j])
    dice("MODELOS", casos_v1=int(m1.sum()), casos_2=len(d)); del D, pi, E
    fijas = [(q, mo, h, "suba") for q in ("v1", "modelo2") for mo in ("siempre", "tension") for h in (60, 120)]; test = [("testigo", "siempre", 60, "suba"), ("testigo", "tension", 120, "suba")]; todas = fin + fijas + test; ac = {}; ex = [k for k in G if k != "ESCUELA"]
    for nom in ex:
        P, tk, fe, ind = G[nom][:4]; PP.OPC.update(entrada="C" if nom in ("EUROPA", "ARGENTINAS") else "O", monto=2e4 if nom == "ARGENTINAS" else 0.0); D = Mesa(P, fe, "2003"); pi, po = pist_ok(D, ind if ind is not None else np.exp(np.nancumsum(np.nan_to_num(D.med)))); dice(nom, papeles=int(D.ok.any(0).sum()), desde=min(fe), hasta=max(fe), dias_de_tension_pct=r2(D.M["tension"][D.ok.any(1)].mean() * 100))
        ok = D.ok & po; d, j = np.nonzero(ok); pun = {}
        for q, f in (("v1", lambda: v1.predict_proba(X1(pi, d, j))[:, 1]), ("modelo2 60", lambda: mod[60].predict(tabla(D, pi, d, j))), ("modelo2 120", lambda: mod[120].predict(tabla(D, pi, d, j)))): z = np.full(ok.shape, np.nan); z[d, j] = f(); pun[q] = z
        for x in todas:
            s, mo, h, pu = x; c = D.casos(pun["v1"] if s == "v1" else pun[f"modelo2 {h}"] if s == "modelo2" else D.S[s], mo, h, pu); dice(nom, senal=s, momento=mo, ruedas=h, punta=pu, **ficha(c, pu, R))
            if nom != "ARGENTINAS": ac.setdefault(x, {})[nom] = c
        if nom != "ARGENTINAS":
            dice(nom + "_INFORMA_TODAS", tabla=[[s, mo, h, pu, f["casos"], f["neta"], f["t"]] for s in SEN for mo in MOM for h in HS for pu in ("suba", "baja") if not (f := ficha(D.casos(D.S[s], mo, h, pu), pu, R)).get("pocos")])
        del D, pi, pun
    for x, v in ac.items():
        s, mo, h, pu = x; nt = {k: (c[1] - COM if pu == "suba" else -c[1] - COM) for k, c in v.items()}; b, n = np.concatenate([c[0] for c in v.values()]), np.concatenate(list(nt.values())); g = rango99(b, n, R) if len(n) > 60 else [0, 0]
        m = {k: r2(z.mean()) if len(z) else None for k, z in nt.items()}; dice("VARA", senal=s, momento=mo, ruedas=h, punta=pu, neta_por_grupo=m, juntos=r2(n.mean()) if len(n) else None, rango99=g, PASA=bool(len(m) == 3 and all(z is not None and z > 0 for z in m.values()) and g[0] > 0))


def lista(url, col, suf=None):
    import requests
    for t in pd.read_html(io.StringIO(requests.get(url, headers={"User-Agent": "Mozilla/5.0 (prueba personal)"}, timeout=40).text)):
        c = [x for x in t.columns if str(x).strip().lower() in col]
        if c and len(t) >= 30: return sorted({(s if suf is None or s.endswith(suf) else s.rstrip(".") + suf) for s in (str(x).strip().upper() for x in t[c[0]]) if s and s != "NAN"})
    return []


def main():
    from mesa.datos import gratis
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=946684800&period2={int(time.time())}" if r == "max" else viejo(r)
    esc = json.loads((Path(__file__).resolve().parents[1] / "config" / "dabul_v1.json").read_text(encoding="utf-8"))["escuela"]; sx = gratis.yahoo_ohlcv("SPY", "max"); cal = [x["fecha"] for x in sx]; spy = np.array([x["c"] for x in sx], float); G = {}
    arma = lambda S, f: PP.panel({t: v for t, v in S.items() if len(v) > 600}, f); P, tk = arma(A.bajar(esc, "max"), cal); G["ESCUELA"] = (P, tk, cal, spy); ced = set(PP.universo("cedears"))
    w = "https://en.wikipedia.org/wiki/"
    for nom, u in (("SP400", "List_of_S%26P_400_companies"), ("SP600", "List_of_S%26P_600_companies")): l = [t for t in lista(w + u, ("symbol", "ticker symbol", "ticker")) if t not in ced]; P, tk = arma(A.bajar(l, "max"), cal); G[nom] = (P, tk, cal, spy); dice("BAJADA", grupo=nom, pedidos=len(l), con_datos=len(tk))
    eu = lista(w + "FTSE_100_Index", ("ticker",), ".L") + lista(w + "DAX", ("ticker",)) + lista(w + "CAC_40", ("ticker",))
    def baja(t): return gratis.yahoo_ohlcv(t if "." not in t[:-3] else t[:-3].replace(".", "-") + t[-3:], "max")
    with ThreadPoolExecutor(6) as ex: S = {t: v for t, v in zip(eu, ex.map(baja, eu)) if len(v) > 600}
    cu = pd.Series([x["fecha"] for v in S.values() for x in v]).value_counts(); f = sorted(cu[cu >= 40].index); P, tk = arma(S, f); G["EUROPA"] = (P, tk, f, None); dice("BAJADA", grupo="EUROPA", pedidos=len(eu), con_datos=len(tk))
    from mesa.agentes.anticipadores import sin_saltos
    ccl = pd.Series(gratis.series_macro(30)["ccl"]).sort_index(); S = {}
    for t in [t for t in PP.universo("acciones") if "." not in t]:
        v = sin_saltos(gratis.yahoo_ohlcv(t + ".BA", "max"))
        if len(v) < 600: continue
        k = ccl.reindex(ccl.index.union([x["fecha"] for x in v])).ffill(); S[t] = [{**x, **{q: x[q] / k[x["fecha"]] for q in "ohlc"}} for x in v if k[x["fecha"]] == k[x["fecha"]]]
    cu = pd.Series([x["fecha"] for v in S.values() for x in v]).value_counts(); f = sorted(cu[cu >= 15].index); P, tk = arma(S, f); G["ARGENTINAS"] = (P, tk, f, None); correr(G, esc)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
