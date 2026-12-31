"""30/12/2026 (Clau, por un tweet sobre bots con Claude): la prueba de «ida y vuelta» sobre las reglas que hoy pueden originar una compra.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, ArgentinaDatos, SEC, lista del S&P 500): sin IOL, IA, base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados.
La historia se corta en 3 partes iguales por fecha.
  IDA: se ajustan los valores de la regla con las partes 1 y 2 y se examina en la 3. VUELTA: se ajustan con 2 y 3 y se examina en la 1.
  MEDIO (solo informa): se ajustan con 1 y 3 y se examina en la 2.
Ajustar = elegir, entre los valores de GRILLA (los de la mesa y sus vecinos), los de mayor ganancia por compra contra el grupo en las mismas ruedas,
  con 1,2% de comisión. Hacen falta 60 compras para ajustar (argentinas 30) y 30 en la parte escondida (argentinas 20).
Vara. PASA si en la IDA y en la VUELTA la parte escondida:
  (a) le gana al grupo con comisión, (b) tiene factor de ganancia neto de 1,1 o más (lo ganado sobre lo perdido),
  (c) conserva al menos la mitad de la ventaja del ajuste, y además (d) ningún valor elegido se mueve más de un paso entre la IDA y la VUELTA.
Informa: los valores de HOY en cada parte y en qué puesto quedan; y la misma cuenta sin comisión.
Calibración (200 vueltas): las mismas señales repartidas a otros papeles al azar, sin comisión (cuántas pasan sin ventaja) y sumándoles 3 puntos por
  compra después de la comisión (cuántas pasan con ventaja verdadera).
Compras: CEDEARs y S&P a la apertura siguiente; argentinas (dólares CCL) al cierre siguiente y con US$ 100.000 por día. Un papel no se repite mientras
  sigue abierto. Una compra que cierra en la parte siguiente se descarta.
Anticipador ARG: aprende de nuevo en cada ajuste solo con las partes permitidas; los valores se eligen aprendiendo en una y mirando la otra.
Afuera: Anticipador Mundo (trabaja a 5 ruedas y la mesa pide 10: hoy no origina compras) y Profesionales (sin historia del consenso).
Límites: ninguna parte es virgen (la mesa eligió sus reglas mirando estos años); solo papeles que hoy existen; sin dividendos, alarmas, filtros ni Comité.
"""
import csv, io, itertools, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_cuatro_controles as CC
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

COSTO, INI = 1.2, 260
RUTAS = {"IDA": ((0, 1), 2), "VUELTA": ((1, 2), 0), "MEDIO": ((0, 2), 1)}
r2 = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)
sale = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, default=lambda z: z.item()) for x in a], flush=True)

# regla -> (ejes {nombre: valores en orden}, valores de hoy). «ruedas» es siempre el plazo.
GRILLA = {
    "cazador_gap": ({"salto": (.03, .04, .06), "volumen": (2.0, 2.5, 3.5), "ruedas": (20, 60)}, (.04, 2.5, 20)),
    "cazador_maximo52": ({"ventana": (126, 252), "volumen": (1.2, 1.5, 2.0), "ruedas": (20, 60)}, (252, 1.5, 20)),
    "cazador_tendencia": ({"fuerza": (.6, .7, .8), "cerca_max": (.75, .85), "ruedas": (20, 60)}, (.7, .75, 20)),
    "cazador_contraccion": ({"apriete": (.25, .35, .45), "cerca_max": (.85, .90, .95), "ruedas": (20, 60)}, (.35, .90, 20)),
    "wallstreet": ({"media": (150, 200, 250), "momentum": (.6, .7, .8), "ruedas": (20, 60)}, (200, .7, 60)),
    "historia_acompana": ({"suben": (.60, .65, .70), "promedio": (2.0, 3.0, 4.0), "ruedas": (20, 40, 60)}, (.65, 3.0, 40)),
    "panico_gana": ({"caida": (-.08, -.10, -.15), "volumen": (1.25, 1.5, 2.0), "ruedas": (20, 63)}, (-.10, 1.5, 63)),
    "panico": ({"caida": (-.08, -.10, -.15), "volumen": (1.25, 1.5, 2.0), "ruedas": (20, 63)}, (-.10, 1.5, 63)),
    "rebote": ({"desde_max": (-.25, -.30, -.35), "mes": (-.10, -.15, -.20), "ruedas": (20, 63)}, (-.30, -.15, 63)),
    "retroceso": ({"rsi": (25, 30, 35), "ruedas": (20, 63)}, (30, 63)),
}


# ---------- señales con los valores sueltos ----------
def fabrica(P, lados=None, gana=None):
    """{regla: función(valores sin el plazo) -> matriz de señales}. Con los valores de hoy da lo mismo que las reglas de la mesa (se verifica)."""
    O, H, L, C, V = (P[k] for k in "OHLCV"); T = len(C)
    with np.errstate(all="ignore"):
        m50, m150, m200 = (rol(C, n, "mean") for n in (50, 150, 200)); mx = {n: rol(C, n, "max") for n in (126, 252)}; mn = rol(C, 252, "min")
        v20 = atras(rol(V, 20, "mean"), 1); rs = pd.DataFrame(C / atras(C, 126) - 1).rank(axis=1, pct=True).to_numpy()
        ap = (rol(C, 10, "max") / rol(C, 10, "min") - 1) / (rol(C, 50, "max") / rol(C, 50, "min") - 1)
        salto, rv = O / atras(C, 1) - 1, np.where(v20 > 0, V / v20, np.nan); firme = (C - L) / np.maximum(H - L, 1e-9) >= .5
        m20d = C / atras(C, 20) - 1; dm60 = C / rol(C, 60, "max") - 1; vr = rol(V, 20, "mean") / atras(rol(V, 40, "mean"), 20)
        d = np.diff(C, axis=0, prepend=C[:1]); em = lambda x: pd.DataFrame(x).ewm(span=27, adjust=False).mean().to_numpy()
        up, dn = em(np.maximum(d, 0)), em(np.maximum(-d, 0)); rsi = 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))
        base_t = (C > m50) & (m50 > m150) & (m150 > m200) & (m200 > atras(m200, 20)) & (C >= 1.3 * mn)
        mom = atras(C, 21) / atras(C, 252) - 1; momf = np.where(np.isfinite(mom).any(1)[:, None], mom, 0); medias = {n: rol(C, n, "mean") for n in (150, 200, 250)}
    dia = np.arange(T)[:, None]
    def q(f):
        def g(*a):
            with np.errstate(all="ignore"): return np.asarray(f(*a), bool)
        return g
    s = {"cazador_gap": q(lambda g, v: (salto >= g) & (rv >= v) & firme & (dia >= 260)), "cazador_maximo52": q(lambda n, v: (C >= atras(mx[n], 1)) & (rv >= v)),
         "cazador_tendencia": q(lambda f, k: base_t & (C >= k * mx[252]) & (rs >= f)), "cazador_contraccion": q(lambda a, k: (ap < a) & (C >= k * mx[252]) & (C > m50)),
         "panico": q(lambda c, v: (m20d <= c) & (m20d >= -.60) & (vr >= v) & (vr <= 10) & (dia >= 61)),
         "rebote": q(lambda a, b: (dm60 <= a) & (m20d <= b)), "retroceso": q(lambda x: (C > m200) & (rsi < x) & (atras(rsi, 1) >= x) & (dia >= 220))}
    if gana is not None: s["panico_gana"] = lambda c, v: s["panico"](c, v) & gana
    if lados:
        spy, vix, tnx = lados; clima = np.where(spy > pd.Series(spy).rolling(200).mean().to_numpy(), .5, -.5) + np.where(vix >= 30, -.3, np.where(vix <= 16, .2, 0))
        clima = clima - np.where(tnx - np.r_[np.full(20, np.nan), tnx[:-20]] >= .25, .2, 0)
        with np.errstate(all="ignore"): cor = {p: np.nanquantile(momf, p, axis=1)[:, None] for p in (.6, .7, .8)}
        s["wallstreet"] = q(lambda n, p: (C > medias[n]) & (mom >= cor[p]) & (clima > -.4)[:, None])
        n_, _, _, s20, p20 = CC.parecidos(C); s["historia_acompana"] = q(lambda a, b: (n_ >= 8) & (s20 >= a) & (p20 >= b))
    return s


# ---------- cuentas ----------
def partes(T, lo):
    c = np.linspace(lo, T, 4).astype(int); return [(c[k], c[k + 1]) for k in range(3)]


def ubicar(d, h, ps):
    """Parte de cada compra; -1 si cierra después de que termina su parte."""
    k = np.full(len(d), -1)
    for i, (a, b) in enumerate(ps): k[(d >= a) & (d + h < b)] = i
    return k


def fp(neto):
    a, b = neto[neto > 0].sum(), -neto[neto < 0].sum(); return float(a / b) if b > 0 else np.inf


def resumen(ex, neto, k, cuales):
    q = np.isin(k, cuales); n = int(q.sum()); return {"n": n, "exceso": float(ex[q].mean()) if n else np.nan, "fp": fp(neto[q]) if n else np.nan, "neto": float(neto[q].mean()) if n else np.nan}


def t_trim(x, d, fe):
    if len(x) < 20: return None
    q = pd.Series(x - x.mean()).groupby([f"{fe[i][:4]}-{(int(fe[i][5:7]) - 1) // 3}" for i in d]).sum(); G = len(q)
    if G < 3: return None
    return r2(x.mean() / (np.sqrt((q ** 2).sum() * G / (G - 1)) / len(x)))


def elegir(tabla, minimo):
    """tabla: {valores: resumen del ajuste}. El de mayor exceso con compras suficientes."""
    v = {c: x for c, x in tabla.items() if x["n"] >= minimo and np.isfinite(x["exceso"])}
    return max(v, key=lambda c: v[c]["exceso"]) if v else None


def pasos(ejes, a, b): return {e: abs(v.index(x) - v.index(y)) for (e, v), x, y in zip(ejes.items(), a, b)}


def veredicto(ejes, r, min_f):
    """r: {ruta: (valores, ajuste, escondida)}"""
    if any(r.get(k) is None for k in ("IDA", "VUELTA")): return None, {"motivo": "pocas compras para ajustar"}
    if min(r[k][2]["n"] for k in ("IDA", "VUELTA")) < min_f: return None, {"motivo": "pocas compras en la parte escondida"}
    c = {}
    for k in ("IDA", "VUELTA"):
        _, a, e = r[k]; c[k] = {"gana_al_grupo": e["exceso"] > 0, "fp_1.1": e["fp"] >= 1.1, "conserva_mitad": e["exceso"] >= a["exceso"] / 2}
    p = pasos(ejes, r["IDA"][0], r["VUELTA"][0]); c["valores_quietos"] = max(p.values()) <= 1
    ok = c["valores_quietos"] and all(all(c[k].values()) for k in ("IDA", "VUELTA")); return bool(ok), {**c, "pasos": p}


def rutas(ex, minimo, suma=0.0):
    """ex: {valores: (exceso, neto, parte)} -> {ruta: (valores, ajuste, escondida)}"""
    out = {}
    for ruta, (aj, es) in RUTAS.items():
        t = {c: resumen(x + suma, n + suma, k, aj) for c, (x, n, k) in ex.items()}; b = elegir(t, minimo)
        if b is None: out[ruta] = None; continue
        x, n, k = ex[b]; out[ruta] = (b, t[b], resumen(x + suma, n + suma, k, (es,)))
    return out


def examinar(nom, regla, ejes, hoy, casos, ps, fe, arg, Fs, G, calibrar):
    """casos: {valores: (d, j)}"""
    ma, me = (30, 20) if arg else (60, 30); ex, sc = {}, {}
    for c, (d, j) in casos.items():
        h = c[-1]; g = Fs[h][d, j]; k = ubicar(d, h, ps); ex[c] = (g - COSTO - G[h][d], g - COSTO, k); sc[c] = (g - G[h][d], g, k)
    r = rutas(ex, ma); ok, det = veredicto(ejes, r, me); f = {"regla": regla, "pasa": ok, "detalle": det}
    red = lambda x: {"n": x["n"], "exceso": r2(x["exceso"]), "fp": r2(x["fp"]), "neto": r2(x["neto"])}
    for ruta in RUTAS:
        if r[ruta] is None: f[ruta] = None; continue
        b, a, e = r[ruta]; x, _, k = ex[b]; q = k == RUTAS[ruta][1]
        f[ruta] = {"valores": dict(zip(ejes, b)), "ajuste": red(a), "escondida": {**red(e), "t": t_trim(x[q], casos[b][0][q], fe)}}
    s = rutas(sc, ma); f["sin_comision"] = {"pasa": veredicto(ejes, s, me)[0], **{k: None if v is None else {"valores": list(v[0]), "ajuste": r2(v[1]["exceso"]), "escondida": r2(v[2]["exceso"])} for k, v in s.items()}}
    f["hoy"] = {}
    for h in ejes["ruedas"]:  # los valores de hoy, a cada plazo
        c = (*hoy[:-1], h)
        if c not in ex: continue
        z = [red(resumen(*ex[c], (i,))) for i in range(3)]
        pu = []
        for i in range(3):
            o = [resumen(*ex[y], (i,))["exceso"] for y in ex if resumen(*ex[y], (i,))["n"] >= me]; m = z[i]["exceso"]
            pu.append(f"{1 + sum(v > resumen(*ex[c], (i,))['exceso'] for v in o)}/{len(o)}" if m is not None and z[i]["n"] >= me else None)
        f["hoy"][("* " if h == hoy[-1] else "") + str(h)] = {"exceso_por_parte": [x["exceso"] for x in z], "fp": [x["fp"] for x in z], "n": [x["n"] for x in z], "puesto": pu}
    if calibrar:
        R = np.random.default_rng(20261230); nt = Fs[20].shape[1] if 20 in Fs else next(iter(Fs.values())).shape[1]; c0 = c3 = n0 = n3 = 0
        for _ in range(200):
            pe = R.permutation(nt); z0, z3 = {}, {}
            for c, (d, j) in casos.items():
                h = c[-1]; g = Fs[h][d, pe[j]]; v = np.isfinite(g); dd, g = d[v], g[v]; k = ubicar(dd, h, ps); x = g - G[h][dd]; z0[c] = (x, g, k)
            a = veredicto(ejes, rutas(z0, ma), me)[0]; b = veredicto(ejes, rutas(z0, ma, 3.0), me)[0]
            n0 += a is not None; c0 += a is True; n3 += b is not None; c3 += b is True
        f["calibracion"] = {"pasan_sin_ventaja_pct": r2(100 * c0 / n0, 1) if n0 else None, "pasan_con_3_puntos_pct": r2(100 * c3 / n3, 1) if n3 else None}
    sale(nom, f); return f


def preparar(P, hs, en, monto):
    Fs = {h: CC.futuro(P, h, en, monto) for h in hs}
    with np.errstate(all="ignore"): return Fs, {h: np.nanmean(F, axis=1) for h, F in Fs.items()}


def correr(nom, P, fe, S, reglas, en, monto, lo=INI, calibrar=True):
    T = len(fe); ps = partes(T, lo); hs = sorted({h for k in reglas for h in GRILLA[k][0]["ruedas"]} | {20}); Fs, G = preparar(P, hs, en, monto)
    sale(nom, {"papeles": P["C"].shape[1], "ruedas": T, "partes": [[fe[a], fe[b - 1]] for a, b in ps]}); out = []
    for k in reglas:
        ejes, hoy = GRILLA[k]; casos = {}
        for c in itertools.product(*ejes.values()):
            if c[-1] == ejes["ruedas"][0]: M = S[k](*c[:-1]).copy(); M[:lo] = False; memo = M  # el plazo es el último eje: la misma señal sirve
            casos[c] = unicas(memo, Fs[c[-1]], c[-1])
        out.append(examinar(nom, k, ejes, hoy, casos, ps, fe, nom == "ARGENTINAS", Fs, G, calibrar))
    # la tramposa mira el futuro: tiene que pasar. El azar: no
    R = np.random.default_rng(7); F = Fs[20]; ej = {"dado": (0, 1), "ruedas": (20,)}
    with np.errstate(all="ignore"): tr = {(i, 20): unicas(np.where(np.arange(T)[:, None] >= lo, (F - G[20][:, None] > 3) & (R.random(F.shape) < .05), False), F, 20) for i in (0, 1)}
    az = {(i, 20): unicas(np.where(np.arange(T)[:, None] >= lo, R.random(F.shape) < .01, False), F, 20) for i in (0, 1)}
    for n, c in (("testigo_tramposa", tr), ("testigo_azar", az)): examinar(nom, n, ej, (0, 20), c, ps, fe, nom == "ARGENTINAS", Fs, G, False)
    return out


# ---------- Anticipador ARG ----------
def anticipador(P, acc, merv, rp, ccl, fe, tks, lo=80):
    """El modelo de la mesa (mismos rasgos y ajuste). Cada ajuste aprende solo con las partes permitidas."""
    from mesa.agentes import anticipo as A
    ejes, hoy, meta = {"corte": (.85, .90, .95), "ruedas": (20, 40, 60)}, (.90, 20), .12
    m, r, c = (dict(sorted(x.items())) for x in (merv, rp, ccl)); pos, cx = {f: i for i, f in enumerate(fe)}, {}; D, J, X = [], [], []; Y = {h: [] for h in ejes["ruedas"]}
    for j, t in enumerate(tks):
        f = acc[t]; ce = np.array([x["c"] for x in f], float)
        for i in range(80, len(f)):
            if (w := f[i]["fecha"]) not in pos: continue
            if w not in cx: cx[w] = A.contexto_mkt(w, m, r, c)
            D.append(pos[w]); J.append(j); X.append(A.rasgos(f[i - 80:i + 1], 80, cx[w]))
            for h in Y: Y[h].append(np.nan if i + h >= len(f) else float(ce[i + 1:i + 1 + h].max() / (f[i + 1].get("o") or ce[i + 1]) - 1 >= meta))
    D, J, X = np.array(D), np.array(J), np.array(X, float); Y = {h: np.array(y) for h, y in Y.items()}; T = len(fe); ps = partes(T, lo); hs = ejes["ruedas"]; Fs, G = preparar(P, hs, "C", 1e5)
    def senal(h, aprende, mira):
        a = np.zeros(len(D), bool)
        for k in aprende: a |= (D >= ps[k][0]) & (D + h < ps[k][1])
        a &= np.isfinite(Y[h]); b = (D >= ps[mira][0]) & (D < ps[mira][1]); mu, sd = X[a].mean(0), X[a].std(0) + 1e-9
        def arma(q): z = np.clip((X[q] - mu) / sd, -6, 6); return np.hstack([np.ones((len(z), 1)), z, z ** 2])
        Xa, ya = arma(a), Y[h][a]; w = np.zeros(Xa.shape[1])
        for _ in range(500): p = 1 / (1 + np.exp(np.clip(-Xa @ w, -50, 50))); w -= .5 * (Xa.T @ (p - ya) / len(ya) + np.r_[0, w[1:]] / len(ya))
        sa, sb = Xa @ w, arma(b) @ w; out = {}
        for q in ejes["corte"]:
            M = np.zeros((T, len(tks)), bool); s = sb >= np.quantile(sa, q); M[D[b][s], J[b][s]] = True; out[q] = unicas(M, Fs[h], h)
        return out
    def juntar(h, xs):
        d = np.concatenate([x[0] for x in xs]).astype(int); j = np.concatenate([x[1] for x in xs]).astype(int); g = Fs[h][d, j]; return d, (g - COSTO - G[h][d], g - COSTO, ubicar(d, h, ps))
    sale("ARGENTINAS", {"anticipador_partes": [[fe[a], fe[b - 1]] for a, b in ps]}); r, f = {}, {"regla": "anticipador_arg", "hoy_escondido": {}}
    red = lambda x: {"n": x["n"], "exceso": r2(x["exceso"]), "fp": r2(x["fp"]), "neto": r2(x["neto"])}
    for ruta, ((a, b), e) in RUTAS.items():
        t = {}
        for h in hs:
            x, y = senal(h, (a,), b), senal(h, (b,), a)
            for q in ejes["corte"]: t[(q, h)] = resumen(*juntar(h, [x[q], y[q]])[1], (a, b))
        best = elegir(t, 30); r[ruta] = None
        fin = {h: senal(h, (a, b), e) for h in {hoy[1], *( [best[1]] if best else [])}}
        d, z = juntar(20, [fin[20][.90]]); f["hoy_escondido"][ruta] = {**red(resumen(*z, (e,))), "t": t_trim(z[0][z[2] == e], d[z[2] == e], fe)}
        if best:
            d, z = juntar(best[1], [fin[best[1]][best[0]]]); r[ruta] = (best, t[best], resumen(*z, (e,)))
            f[ruta] = {"valores": dict(zip(ejes, best)), "ajuste": red(t[best]), "escondida": {**red(r[ruta][2]), "t": t_trim(z[0][z[2] == e], d[z[2] == e], fe)}}
    f["pasa"], f["detalle"] = veredicto(ejes, r, 20); sale("ARGENTINAS", f); return f


def verificar(P, S, lados):
    """Con los valores de hoy, mis señales tienen que ser las mismas que las de las pruebas anteriores."""
    a = {k: v for k, (v, _) in CC.reglas_cazador(P).items()}; a.update(panico=PP.s_panico(P), rebote=PP.s_rebote(P), retroceso=PP.s_retroceso(P))
    if lados: a["wallstreet"] = CC.regla_wallstreet(P, *lados); a["historia_acompana"] = CC.reglas_comunes(P)["historia_acompana"][0]
    sale("VERIFICA", {k: [int(v[INI:].sum()), int((v[INI:] != S[k](*GRILLA[k][1][:-1])[INI:]).sum())] for k, v in a.items()})


def main(cual):
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    lado = lambda fe, r: [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
    comunes = ["cazador_gap", "cazador_maximo52", "cazador_tendencia", "cazador_contraccion", "wallstreet", "historia_acompana"]
    if cual == "cedears":
        import esceptico as E
        fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(bajar(PP.universo("cedears"), "10y"), fe); L = lado(fe, "10y")
        S = fabrica(P, L); verificar(P, S, L); amplio = S["panico"](-.08, 1.25); amplio[:INI] = False
        g = E.con_ganancia(pd.DataFrame(amplio, fe, tks), SimpleNamespace(cal=fe, tks=tks)).to_numpy(bool); S["panico_gana"] = lambda c, v: S["panico"](c, v) & g
        correr("CEDEARS", P, fe, S, comunes + ["panico_gana"], "O", 0.0)
    elif cual == "sp500":
        ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
        otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
        if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
        P, _ = PP.panel({t: w for t, v in bajar(otras, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe); L = lado(fe, "max"); S = fabrica(P, L); verificar(P, S, L)
        correr("SP500", P, fe, S, comunes, "O", 0.0)
    else:
        from mesa.agentes import anticipadores as AA
        acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10); cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
        fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe); S = fabrica(P); verificar(P, S, None)
        correr("ARGENTINAS", P, fe, S, ["rebote", "panico", "retroceso"], "C", 1e5); anticipador(P, acc, merv, rp, ccl, fe, tks)


if __name__ == "__main__":
    t0 = time.time(); main(sys.argv[1]); print("segundos", round(time.time() - t0))
