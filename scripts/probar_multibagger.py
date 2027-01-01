"""01/01/2027 (Clau, hilo de @hb_stocks "How to find multibagger stocks"): la receta completa, tal cual. SOLO PRUEBA, fuentes públicas, sin IOL, IA, secretos
ni base de la mesa. NO mezclar en main. Definido ANTES de mirar resultados. Las piezas sueltas ya están en la memoria; acá va todo junto.

ENTRADA: lider = a menos de 25% del máximo de 52 semanas, precio > media 50 > media 200 y suba de 6 meses en el 20% más alto · base = en alguna de las 5 ruedas
  anteriores, rango de 15 ruedas menor a 20% y volumen de 10 menor al de 50 · quiebre = máximo de cierre de 52 semanas, volumen de 1,5 veces el de 50 y cierre en el tercio
  alto del día · huella = suba con más volumen que cualquier baja de las 10 ruedas anteriores (en las últimas 10) · contexto = SPY arriba de sus medias de 10 y 20.
  completa = las cinco. Se compra en la rueda siguiente (EE.UU. apertura; argentinas cierre). Una compra por papel a la vez.
SALIDA del hilo: vende un tercio a +13,5%; el resto, al cierre siguiente de perder la media de 20; todo si sube 40% en 5 ruedas; tope 120 ruedas. También 60 ruedas fijas.
VARA 1 (plata): la completa con su salida, neto (1,2%) contra el grupo en las mismas ruedas, mayor a 0 con el rango 95% (por trimestres) arriba de cero, en CEDEARs Y en S&P 500 fuera de CEDEARs.
VARA 2 (¿encuentra las grandes?): la chance de subir 100% en algún cierre de las 63 ruedas siguientes es al menos el doble que la de los papeles IGUAL DE VOLÁTILES del
  mismo día (mismo quinto de volatilidad de 60 ruedas), en los dos, con 10 aciertos o más. Se informa también 50%.
AL REVES: de todas las subas de 100% en 63 ruedas, cuántas tuvieron la señal completa entre 5 ruedas antes y 20 después de arrancar.
Testigos: azar. Límites: solo papeles que hoy existen (los que quebraron no están: infla); sin el filtro de sector en CEDEARs (en S&P se informa con el sector entre los 3 más fuertes
  de 60 ruedas); el ojo del autor sobre el gráfico no se puede probar.
"""
import io, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esceptico as E
import probar_permutacion as PP
from esceptico import p
from probar_macd_semanal import velas_desde

H = 63


def rango(x, f, n=4000):
    q = [f"{z[:4]}-{(int(z[5:7]) - 1) // 3}" for z in f]; g = pd.DataFrame({"x": x, "q": q}).groupby("q")["x"].agg(["sum", "count"]).to_numpy(float)
    R = np.random.default_rng(1); s = g[R.integers(0, len(g), (n, len(g)))].sum(1); return [round(float(z), 2) for z in np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])]


def senales(M, D, spy, sector=None):
    X = lambda k: pd.DataFrame({t: D[t][k] for t in M.tks}).reindex(M.cal); c, v = M.C, M.V; hi, lo = X("high").fillna(c), X("low").fillna(c); m = lambda n: c.rolling(n).mean(); vm = lambda n: v.rolling(n).mean()
    lider = (c >= .75 * c.rolling(252).max()) & (c > m(50)) & (m(50) > m(200)) & ((c / c.shift(126)).where(M.ok).rank(axis=1, pct=True) >= .8)
    q = (hi.rolling(15).max() / lo.rolling(15).min() - 1 < .20) & (vm(10) < vm(50)); base = q.astype(float).shift(1).rolling(5).max() > 0
    quiebre = (c > c.shift(1).rolling(252).max()) & (v >= 1.5 * vm(50).shift(1)) & ((c - lo) >= (hi - lo) * 2 / 3) & (hi > lo)
    d = c.diff(); huella = ((d > 0) & (v > v.where(d < 0, 0).shift(1).rolling(10).max())).astype(float).rolling(10).max() > 0
    s = spy.reindex(M.cal).ffill(); ctx = (s > s.rolling(10).mean()) & (s > s.rolling(20).mean()); K = pd.DataFrame(np.repeat(ctx.to_numpy()[:, None], c.shape[1], 1), c.index, c.columns)
    todo = lider & base & quiebre & huella; S = {"completa": todo & K, "sin_contexto": todo, "sin_base": lider & quiebre & huella & K, "solo_lider": lider}
    if sector:
        r = (c / c.shift(60)).T.groupby(pd.Series(sector).reindex(M.tks)).mean().T.rank(axis=1, ascending=False) <= 3
        S["completa_y_sector"] = todo & K & pd.DataFrame({t: r[sector[t]] if sector.get(t) in r else False for t in M.tks}, c.index)
    S["azar"] = pd.DataFrame(np.random.default_rng(4).random(c.shape) < .004, c.index, c.columns) & (m(200) > 0); return S


def plan(C, m20, i, j, e):
    """[(rueda de salida, parte)] con precios de cierre. Compra en i+1."""
    n = len(C); out, resto, parcial = [], 1., False
    for t in range(i + 1, min(i + 121, n - 1)):
        x = C[t, j]
        if x / C[max(t - 5, i), j] - 1 >= .4: out.append((t, resto)); return out
        if not parcial and x >= e * 1.135: out.append((t, 1 / 3)); resto -= 1 / 3; parcial = True
        if x < m20[t, j]: out.append((t + 1, resto)); return out
    t = min(i + 120, n - 1); out.append((t, resto)); return out


def correr(g, D, cal, entrada, monto, spy, sector=None):
    M = E.Mercado(D, cal, entrada, monto); S = senales(M, D, spy, sector); C, m20 = M.C.to_numpy(), M.C.rolling(20).mean().to_numpy(); En = M.E.shift(-1).to_numpy(); ok = M.ok.to_numpy(); T = len(cal)
    p("@I", grupo=g, papeles=len(M.tks), desde=cal[0], hasta=cal[-1]); mx = (M.C[::-1].rolling(H, min_periods=H).max()[::-1].shift(-1) / M.E.shift(-1) - 1).where(M.ok).to_numpy()
    vol = M.C.pct_change().rolling(60).std().where(M.ok).rank(axis=1, pct=True).to_numpy(); qv = np.ceil(np.nan_to_num(vol, nan=0) * 5); R60 = M.ret(60)
    for k, s in S.items():
        A = s.fillna(False).to_numpy(bool) & ok; f, ex, ne, di, fo, r60 = [], [], [], [], [], []; hit = {.5: [0, 0., 0.], 1.: [0, 0., 0.]}; n63 = 0
        if k != "solo_lider":
            for j in range(A.shape[1]):
                libre = 260
                for i in np.flatnonzero(A[:, j]):
                    if i < libre or i + 122 >= T: continue
                    e = En[i, j]
                    if not (np.isfinite(e) and e > 0): continue
                    ps = plan(C, m20, i, j, e); mio = sum(w * (C[t, j] / e - 1) for t, w in ps) * 100; gr = 0.
                    for t, w in ps:
                        z = (C[t] / En[i] - 1)[ok[i]]; gr += w * np.nanmean(np.clip(z, -.9, 5)) * 100
                    ne.append(mio - E.CI); ex.append(mio - E.CI - gr); f.append(cal[i]); di.append(ps[-1][0] - i); libre = ps[-1][0]
            co = E.compras(pd.DataFrame(A, M.C.index, M.C.columns), R60, 60, 260); d60 = np.array([x[0] for x in co], int); gm = R60.mean(axis=1).to_numpy(); x60 = np.array([x[2] for x in co]) - E.CI - gm[d60] if len(co) else np.array([])
        # ¿encuentra las grandes? una señal por papel cada 63 ruedas
        casos = []
        for j in range(A.shape[1]):
            libre = 260
            for i in np.flatnonzero(A[:, j] & np.isfinite(mx[:, j])):
                if i >= libre: casos.append((i, j)); libre = i + H
        for i, j in casos:
            mis = np.isfinite(mx[i]) & (qv[i] == qv[i, j]); mis[j] = False
            if mis.sum() < 3: continue
            n63 += 1
            for u, h in hit.items(): h[0] += mx[i, j] >= u; h[1] += (mx[i][mis] >= u).mean(); h[2] += np.nanmean((mx[i] >= u)[np.isfinite(mx[i])])
        r = dict(grandes={f"+{int(u * 100)}%": dict(aciertos=int(h[0]), de=n63, pct=round(h[0] / max(n63, 1) * 100, 2), igual_de_volatiles=round(h[1] / max(n63, 1) * 100, 2), cualquiera=round(h[2] / max(n63, 1) * 100, 2)) for u, h in hit.items()})
        if k != "solo_lider" and len(ne) >= 20:
            ne, ex = np.array(ne), np.array(ex); med = sorted(f)[len(f) // 2]; z = np.array(f) < med; m = lambda x: round(float(np.mean(x)), 2); rr = rango(ex, f)
            r.update(compras=len(ne), neto=m(ne), mediana=round(float(np.median(ne)), 2), ganan=round(float((ne > 0).mean() * 100)), contra_grupo=m(ex), rango=rr, mitades=[m(ex[z]), m(ex[~z])], sin_5_mejores=m(np.sort(ex)[:-5]), ruedas=round(float(np.mean(di))),
                     a_60_fijas=dict(n=len(x60), contra_grupo=m(x60), rango=rango(x60, [cal[i] for i in d60])), pasa_plata=bool(m(ex) > 0 and rr[0] > 0))
        b = r["grandes"]["+100%"]; r["pasa_grandes"] = bool(b["aciertos"] >= 10 and b["pct"] >= 2 * b["igual_de_volatiles"]); p("@@", grupo=g, regla=k, **r)
    # al revés: arranque = la rueda desde la que después subió 100% en 63 ruedas; una por papel cada 126
    A = S["completa"].fillna(False).to_numpy(bool); L = S["solo_lider"].fillna(False).to_numpy(bool); n = con = li = 0; fut = (M.C[::-1].rolling(H).max()[::-1].shift(-1) / M.C - 1).where(M.ok).to_numpy()
    for j in range(A.shape[1]):
        libre = 260
        for i in np.flatnonzero(fut[:, j] >= 1):
            if i < libre: continue
            fin = min(i + 20, T); b = i + int(np.argmin(C[i:fin, j])); n += 1; con += A[max(0, b - 5):b + 21, j].any(); li += L[max(0, b - 5):b + 1, j].any(); libre = i + 126
    p("@R", grupo=g, subas_de_100=n, con_la_senal_completa=int(con), ya_eran_lideres=int(li))


def main():
    spy = velas_desde("SPY"); cal = list(spy.index); sc = spy["close"]; ced = PP.universo("cedears")
    w = next(t for t in pd.read_html(io.StringIO(requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", headers=E.UA, timeout=40).text)) if "Symbol" in t.columns and len(t) > 300)
    sec = {str(a).strip().upper(): b for a, b in zip(w["Symbol"], w["GICS Sector"])}; sp = sorted(set(sec) - set(ced) - {"BRK.B", "GOOG"})
    for g, tks, ca, se in (("cedears", ced, [f for f in cal if f >= "2016-12-01"], None), ("sp500", sp, cal, sec)):
        with ThreadPoolExecutor(6) as ex: D = dict(zip(tks, ex.map(lambda t: velas_desde(t.replace(".", "-")), tks)))
        D = {t: E.sin_rotos(v[v.index >= ca[0]]) for t, v in D.items() if v is not None}; correr(g, {t: v for t, v in D.items() if len(v) > 320}, ca, "open", 0, sc, se)
    B = {t: E.sin_rotos(v) for t, v in E.varias(PP.universo("acciones"), ".BA").items()}; D = {}
    cs = pd.Series({x["fecha"]: float(x["venta"]) for x in E.baja_json("https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui") if x.get("venta")}).sort_index()
    for t, v in B.items():
        k = cs.reindex(cs.index.union(v.index)).ffill().reindex(v.index); x = v.copy()
        for q in ("open", "high", "low", "close"): x[q] = v[q] / k
        x = x[k.notna()]
        if len(x) > 320: D[t] = x
    cu = pd.Series([f for v in D.values() for f in v.index]).value_counts(); correr("argentinas", D, sorted(cu[cu >= .4 * len(D)].index), "close", 1e5, sc)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
