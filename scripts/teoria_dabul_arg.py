"""30/12/2026 (pedido de Clau): la Teoría Dabul en ACCIONES ARGENTINAS, con la historia más larga que hay: 2000 a 2026. SOLO PRUEBA. NO mezclar en main.
Usa IOL (autorizado por Clau: gastar lo del mes dejando 100): una consulta por papel. Sin IA, sin cartera; de la base de la mesa solo el contador de consultas.

DATOS. Precios de IOL ajustados (desde 12/2001) y Yahoo para 2000-2001. Si un día las dos fuentes difieren más de 15%, vale la que menos salta. Todo en dólares CCL; antes de
  2013 el CCL sale de comparar 13 papeles con su ADR. Se suman empresas que ya no cotizan, para no mirar solo a las que sobrevivieron. No hay historia pública diaria anterior a 2000.
Definido ANTES de mirar; no se ajusta:
  Mismas etapas y pistas que la v1, a 60 ruedas. Papeles que operan US$ 20.000 o más por día (informa: 100.000). Días con 10 papeles o más. Compra al cierre del día siguiente. Comisión 1,2%.
  Aviso = el 20% de papeles con más chance ese día (en CEDEARs era 10%, acá hay menos papeles). Un aviso por papel cada 20 ruedas. Rango 99% por semestres.
0) ¿SE MUEVEN EN BLOQUE? Qué parte de que un papel entre en una etapa se explica solo por el día (igual para todos). Argentinas contra CEDEARs. Y relación entre papeles, a 20 ruedas.
1) LA v1 TAL CUAL (aprendió con CEDEARs) en argentinas: todo 2001-2026 y por época (hasta 2008, 2009-2018, desde 2019; la última ya se había visto con otros datos).
2) TEORÍA PROPIA ARGENTINA: aprende con todos los papeles de 2001 a 2013 (modelo de 26 pistas, con el promedio argentino en vez del SPY; y regla de hasta 2 pistas) y se examina desde 4/2014.
   AVISA si aparece más que en los demás el mismo día (rango sobre cero). GANA si contra el grupo rinde más de 1,2 (rango). Testigo: la tramposa.
3) EL MOMENTO DEL PAÍS: etapas del promedio argentino en dólares. Seis condiciones, elegidas antes: promedio arriba de su media de 200; subió en 60 ruedas; riesgo país bajó en 60 ruedas;
   riesgo país debajo de su promedio de 250; promedio 30% o más debajo de su máximo del año; SPY arriba de su media de 200. (Riesgo país: el del día anterior.)
   SIRVE si la suba o la baja cambia de frecuencia entre "sí" y "no" con el rango 99% lejos de cero Y con el mismo signo en 2001-2013 y 2014-2026.
"""
import json, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=False)
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import teoria_dabul as TD
import teoria_dabul_historia as HI
from probar_permutacion import atras, rol
from teoria_dabul import ETAPAS, dice, r2

RESERVA = 100
PAR = {"GGAL": "GGAL", "YPFD": "YPF", "BMA": "BMA", "TGSU2": "TGS", "TECO2": "TEO", "BBAR": "BBAR", "PAMP": "PAM", "EDN": "EDN", "CRES": "CRESY", "IRSA": "IRS", "SUPV": "SUPV", "CEPU": "CEPU", "LOMA": "LOMA"}
IDAS = ["ACIN", "PBE", "TS", "BRIO", "MVIA", "PSUR", "JMIN", "INDU", "CAPU", "PETR", "DYCA", "PERK", "ESME", "TEAR", "ATAN", "IRCP", "NORT6", "ESTR", "COLO", "BUHO"]
VER = ["GGAL", "YPFD", "PAMP", "BMA", "BBAR", "SUPV", "VALO", "BYMA", "TXAR", "ALUA", "LOMA", "HARG", "TGSU2", "TGNO4", "CEPU", "EDN", "TRAN", "METR", "TECO2", "CVH", "CRES", "IRSA", "COME", "MIRG", "MOLI", "LEDE"]


def ccl_largo(Y, adr, oficial):
    """CCL implícito: mediana de los pares local/ADR, cada uno llevado al nivel del CCL publicado desde 2023."""
    d = {}
    for l, a in PAR.items():
        if Y.get(l) and adr.get(a):
            x = (pd.Series({q["fecha"]: q["c"] for q in Y[l]}) / pd.Series({q["fecha"]: q["c"] for q in adr[a]})).dropna(); d[l] = x / (x / oficial.reindex(x.index)).dropna()["2023":].median()
    M = pd.DataFrame(d).sort_index(); m = M.median(axis=1).where(M.notna().sum(axis=1) >= 3).dropna(); suave = m.rolling(5, center=False, min_periods=1).median(); return m.where(np.log(m / suave).abs() < .25, suave)


def unir(iol, yah, ccl):
    """Una serie en dólares a partir de las dos fuentes, encadenando variaciones."""
    f = lambda v, k: pd.Series({x["fecha"]: x.get(k) for x in v}, dtype=float)
    ci, cy = f(iol, "cierre"), f(yah, "c"); ci, cy = ci[ci > 0], cy[cy > 0]; idx = sorted(set(ci.index) | set(cy.index)); idx = [x for x in idx if x >= "2000"]
    if len(idx) < 400: return []
    a, b = np.log(ci.reindex(idx).ffill()).diff(), np.log(cy.reindex(idx).ffill()).diff(); hay = a.notna(); r = np.where(hay & b.notna() & ((a - b).abs() > .15), np.where(a.abs() <= b.abs(), a, b), np.where(hay, a, b)); r = pd.Series(r, idx).fillna(0)
    for i in range(len(r) - 1):  # precio suelto de un solo día: sube y vuelve
        if abs(r.iloc[i]) > .35 and abs(r.iloc[i] + r.iloc[i + 1]) < .15: r.iloc[i + 1] += r.iloc[i]; r.iloc[i] = 0
    c = np.exp(r.cumsum()); ult = ci.iloc[-1] if len(ci) else cy.iloc[-1]; c = c * ult / c.iloc[-1]; cc = ccl.reindex(sorted(set(ccl.index) | set(idx))).ffill().reindex(idx); usd = c / cc; out = []
    base = {k: (f(iol, n) / ci).clip(.75, 1.33) for k, n in (("o", "apertura"), ("h", "maximo"), ("l", "minimo"))}; bay = {k: (f(yah, k) / cy).clip(.75, 1.33) for k in "ohl"}; q = {k: base[k].reindex(idx).fillna(bay[k].reindex(idx)).fillna(1) for k in "ohl"}
    monto = (f(yah, "v") * f(yah, "c")).reindex(idx).fillna(0); mi = (f(iol, "volumen") * ci).reindex(idx).fillna(0); monto = np.maximum(monto, mi) / cc
    for k, x in enumerate(idx):
        u = usd.iloc[k]
        if u > 0 and u == u: o, h, l = (q[z].iloc[k] * u for z in "ohl"); out.append({"fecha": x, "o": o, "h": max(h, o, u), "l": min(l, o, u), "c": u, "v": monto.iloc[k] / u if monto.iloc[k] == monto.iloc[k] else 0})
    return out


def bajar_iol(tks):
    from mesa.datos.consumo import Consumo
    from mesa.datos.iol import IOL
    from mesa.nucleo.almacen import almacen_por_defecto
    a = almacen_por_defecto(); c = Consumo(a); iol, out, ini, mal = IOL(c, almacen=a), {}, c.total, []
    try:
        for t in tks:
            if c.tope - c.total <= RESERVA + 1000: print("freno de consumo"); break  # margen de sobra sobre los 100 que pidió dejar
            try: out[t] = [x for x in iol.historial(t, date(1990, 1, 1), date(2026, 12, 30)) if x.get("cierre") and x["fecha"]]
            except Exception as ex: mal.append(t); out[t] = []
            time.sleep(.2)
    finally: c.guardar()
    print("@@ IOL", {"consultas_usadas": c.total - ini, "quedan": c.tope - c.total, "sin_respuesta": mal}, flush=True); return out


def bloque(nom, D, ok):
    """Parte de la variación de cada etapa que se explica por el día, y relación típica entre papeles."""
    f = {}
    for e in ETAPAS:
        Y = np.where(ok, D["E"][e], np.nan); m = np.nanmean(Y, axis=1); n = ok.sum(1); g = np.nansum(Y) / n.sum(); f[e] = r2(((n * (m - g) ** 2)[n > 0].sum() - g * (1 - g) * (n > 0).sum()) / (g * (1 - g) * n.sum()) * 100)
    C = pd.DataFrame(np.where(ok, D["P"]["C"], np.nan)); x = np.log(C / C.shift(20)).iloc[::20].clip(-1, 1); x = x.loc[:, x.notna().sum() >= 40]; k = x.corr(min_periods=30).to_numpy(); k = k[np.triu_indices(len(k), 1)]; dice(nom, {"explicado_por_el_dia_pct": f, "relacion_entre_papeles_mediana": r2(np.nanmedian(k)), "papeles": x.shape[1]})


def examen(nom, D, mod, desde, hasta, minimo=10, corte=.8, reglas=None, col=None):
    from sklearn.metrics import roc_auc_score
    R = np.random.default_rng(20261233); fe = D["fe"]; ok = D["ok"] & ((fe >= desde) & (fe < hasta))[:, None]; ok &= (ok.sum(1) >= minimo)[:, None]; d, j = np.nonzero(ok); res = {}
    if len(d) < 1500: dice(nom, {"pocos": len(d)}); return res
    dice(nom, {"desde": fe[d.min()], "hasta": fe[d.max()], "papeles": int(ok.any(0).sum()), "por_dia_mediana": r2(np.median(ok.sum(1)[ok.any(1)]))}); U = TD.contra_dia(D["F60"], ok); GG = {k: TD.contra_dia(D["E"][k], ok) for k in ETAPAS}
    for e in ETAPAS:
        rk = HI.puesto(D, mod, e, ok); m = d % 5 == 0; dice(nom, {"etapa": e, "aparece_siempre_pct": r2(D["E"][e][d, j].mean() * 100), "acierto_de_orden_50_es_moneda": r2(roc_auc_score(D["E"][e][d, j][m], rk[d, j][m]) * 100)})
        res[e, "modelo"] = TD.examinar(nom, e, "modelo (20% más alto del día)", ok & (rk > corte), D["E"][e], GG[e], U, D["F60"], D["sem"], R, GG)
        if reglas and reglas.get(e): res[e, "regla"] = TD.examinar(nom, e, "regla", np.logical_and.reduce([col[i] for i in reglas[e]]) & ok, D["E"][e], GG[e], U, D["F60"], D["sem"], R, GG)
    TD.examinar(nom, "suba", "tramposa", ok & (np.nan_to_num(D["E"]["suba"]) == 1), D["E"]["suba"], GG["suba"], U, D["F60"], D["sem"], R); return res


def indice(P, act):
    with np.errstate(all="ignore"): r = np.where(atras(act.astype(float), 1) == 1, np.log(P["C"] / atras(P["C"], 1)), np.nan); return np.exp(np.nan_to_num(np.nanmean(np.clip(r, -.5, .5), axis=1)).cumsum())


def pais(fe, G, rp, spy):
    C = G[:, None]; E = {k: v[:, 0] for k, v in TD.etapas(C).items()}; g = pd.Series(G); q = pd.Series(rp).shift(1); s = pd.Series(spy); F = np.full(len(G), np.nan); F[:-61] = (G[61:] / G[1:-60] - 1) * 100; sem = TD.semestres(fe); R = np.random.default_rng(20261234); mit = np.array(fe) < "2014"
    ok = np.isfinite(E["suba"]) & np.isfinite(F) & g.rolling(250).max().notna().to_numpy() & q.rolling(250).mean().notna().to_numpy(); dice("PAIS", {"desde": fe[np.flatnonzero(ok)[0]], "dias": int(ok.sum()), "aparece_pct": {k: r2(v[ok].mean() * 100) for k, v in E.items()}, "rinde_60_promedio": r2(F[ok].mean()), "rinde_60_mediana": r2(np.median(F[ok]))})
    tr = TD.tramos(C, {k: v[:, None] for k, v in E.items()}, list(fe), 0, "2001-01"); dice("PAIS_ETAPAS", {k: [[fe[a], fe[z], r2((G[z] / G[a] - 1) * 100)] for e, a, z in tr if e == k] for k in ETAPAS})
    cond = {"promedio arriba de su media de 200": g > g.rolling(200).mean(), "promedio subió en 60 ruedas": g > g.shift(60), "riesgo país bajó en 60 ruedas": q < q.shift(60), "riesgo país debajo de su promedio de 250": q < q.rolling(250).mean(),
            "30% o más debajo del máximo del año": g <= .7 * g.rolling(250).max(), "SPY arriba de su media de 200": s > s.rolling(200).mean()}; u, inv = np.unique(sem[ok], return_inverse=True)
    for n, c in cond.items():
        c = c.to_numpy()[ok]; f = {"si": n, "dias_si_pct": r2(c.mean() * 100)}
        for k, y in (*((e, E[e][ok] * 100) for e in ETAPAS), ("rinde_60", F[ok])):
            dif = lambda m: y[m & c].mean() - y[m & ~c].mean() if (m & c).any() and (m & ~c).any() else np.nan
            ss, sn, ns, nn = (np.bincount(inv, w, len(u)) for w in (y * c, c.astype(float), y * ~c, (~c).astype(float))); i = R.integers(0, len(u), (6000, len(u)))
            with np.errstate(all="ignore"): z = ss[i].sum(1) / sn[i].sum(1) - ns[i].sum(1) / nn[i].sum(1)
            a, b = dif(mit[ok]), dif(~mit[ok]); lim = np.nanpercentile(z, [.5, 99.5]); f[k] = {"si_no": [r2(y[c].mean()), r2(y[~c].mean())], "rango99": [r2(v) for v in lim], "mitades": [r2(a), r2(b)], "sirve": bool((lim[0] > 0 or lim[1] < 0) and a * b > 0)}
        dice("PAIS", f)


def main():
    from mesa.datos import gratis
    from sklearn.ensemble import HistGradientBoostingClassifier
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r)
    viv = [t for t in PP.universo("acciones") if "." not in t]; tk = sorted(set(viv) | set(IDAS)); I = bajar_iol(tk); baja = lambda ts: {t: v for t, v in zip(ts, ThreadPoolExecutor(6).map(lambda t: gratis.yahoo_ohlcv(t, "max"), ts))}
    Y = {t[:-3]: v for t, v in baja([t + ".BA" for t in viv]).items()}; adr = baja(list(PAR.values())); of = pd.Series(gratis.series_macro(40)["ccl"]).sort_index(); ccl = ccl_largo(Y, adr, of); z = np.log(ccl / of.reindex(ccl.index)).dropna().abs(); dice("CCL", {"desde": ccl.index[0], "diferencia_mediana_con_el_publicado_pct": r2(z.median() * 100), "por_anio": {k: r2(v) for k, v in ccl.groupby(ccl.index.str[:4]).median().items()}})
    S = {t: v for t in tk if len(v := unir(I.get(t) or [], Y.get(t) or [], ccl)) > 400}; idas = [t for t in IDAS if t in S and t not in viv]
    cu = pd.Series([x["fecha"] for v in S.values() for x in v]).value_counts(); fe = sorted(cu[cu >= 15].index); P, tks = PP.panel(S, fe); X = pd.DataFrame(np.log(P["C"] / atras(P["C"], 1)), columns=tks)
    for t in list(idas):  # la misma empresa con otro nombre no cuenta dos veces
        k = X.drop(columns=t).corrwith(X[t]); k = k[k > .97]
        if len(k): S.pop(t); idas.remove(t)
    P, tks = PP.panel(S, fe); dice("DATOS", {"papeles": len(tks), "ya_no_cotizan": {t: [S[t][0]["fecha"], S[t][-1]["fecha"]] for t in idas}, "ruedas": len(fe), "desde": fe[0]})
    sp = pd.Series({x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "max")}); spy = sp.reindex(sorted(set(sp.index) | set(fe))).ffill().reindex(fe).to_numpy(float); rp = pd.Series(gratis.series_macro(40)["riesgo_pais"], dtype=float).sort_index(); rp = rp.reindex(sorted(set(rp.index) | set(fe))).ffill().reindex(fe).to_numpy()
    fin = {t: v[-1]["fecha"] for t, v in S.items()}; vive = np.array([[f <= fin[t] for t in tks] for f in fe])  # después de irse no hay precio inventado
    def armar(m, monto): PP.OPC.update(entrada="C", monto=monto); D = HI.armar(P, fe, m); D["ok"] &= vive & (atras((~vive[::-1]).astype(float), 60)[::-1] != 1); return D
    # la v1, entrenada igual que siempre
    PP.OPC.update(entrada="O", monto=0.0); ced = PP.universo("cedears"); corta = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 400}; sx = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sx]
    Pc, tc = PP.panel(corta(A.bajar(ced, "max")), cal); N = len(tc); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True; ms = np.array([x["c"] for x in sx], float); v1, _, casos = HI.entrenar(Pc, tc, cal, ms, esc); dice("ESCUELA_v1", {"casos": casos}); Dc = HI.armar(Pc, cal, ms); bloque("BLOQUE_CEDEARS", Dc, Dc["ok"]); del Dc, Pc
    D = armar(spy, 2e4); bloque("BLOQUE_ARGENTINAS", D, D["ok"])
    for a, z in (("0", "9"), ("0", "2009"), ("2009", "2019"), ("2019", "9")): examen(f"V1_EN_ARGENTINAS_{a}_{z}", D, v1, a, z)
    # 2) la propia
    act = vive & (rol(P["C"] * P["V"], 20, "mean") >= 2e4); G = indice(P, act)
    for monto in (2e4, 1e5):
        D = armar(G, monto); f = D["fe"]; Me = D["ok"] & ((f >= "2001") & (f < "2014") & (np.arange(len(f)) % 5 == 0))[:, None]; Me &= (Me.sum(1) >= 10)[:, None]; d, j = np.nonzero(Me)
        if len(d) < 3000: dice("PROPIA", {"monto": monto, "pocos": len(d)}); continue
        Z = np.column_stack([v[d, j] for v in D["F"].values()]); mod = {e: HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=100, l2_regularization=1, random_state=1).fit(Z, D["E"][e][d, j]) for e in ETAPAS}
        nom, col, cor = TD.condiciones({k: v[d, j] for k, v in D["F"].items()}); XX = np.column_stack(col).astype(np.float32); reg = {}
        for e in ETAPAS: b = [x for x in TD.buscar(XX, TD.contra_dia(D["E"][e], Me)[d, j].astype(np.float32), D["sem"][d], minimo=150) if len(x[3]) <= 2 and any(not nom[i].startswith(("papeles arriba", "SPY en 60")) for i in x[3])]; reg[e] = b[0][3] if b else None; dice("PROPIA_REGLA", {"monto": monto, "etapa": e, "si": [nom[i] for i in reg[e]] if b else None, "t": r2(b[0][0]) if b else None, "casos": b[0][1] if b else 0, "escuela_casos": len(d)})
        examen(f"PROPIA_EXAMEN_{int(monto)}", D, mod, "2014-04", "9", reglas=reg, col=TD.condiciones(D["F"], cor)[1])
    pais(fe, G, rp, spy)
    # galería, por semana y en base 100 (no se publican los precios de IOL)
    D = armar(spy, 2e4)
    for t in VER:
        if t not in tks: continue
        w = tks.index(t); C = P["C"]; i0 = int(np.flatnonzero(np.isfinite(C[:, w]))[0]); tr = TD.tramos(C, D["E"], fe, w, fe[i0]); q = {e: [(C[z, w] / C[a, w] - 1) * 100 for k, a, z in tr if k == e] for e in ETAPAS}
        print("@@G", json.dumps({"t": t, "e": {k: [len(v), r2(np.median(v)) if v else None] for k, v in q.items()}, "f": fe[i0::5], "c": [float(f"{x:.3g}") for x in C[i0::5, w] / C[i0, w] * 100], "tr": [[k[0], fe[a], fe[z]] for k, a, z in tr]}, separators=(",", ":")), flush=True)
    print("@@G", json.dumps({"t": "PROMEDIO", "f": fe[::5], "c": [float(f"{x:.3g}") for x in G[::5] * 100]}, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
