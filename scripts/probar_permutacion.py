"""23/12/2026 (pedido de Clau): test de permutación con 10 años. Las reglas que hoy votan o proponen, ¿tienen ventaja o fue suerte?

Definido ANTES de mirar resultados:
  Reglas ARG (en dólares CCL): rebote en dólares, retroceso de Murphy, pánico (Kostolany), Anticipador ARG.
  Reglas CEDEARs (en dólares, precio de EE.UU.): gap con volumen, sector líder, pánico en empresas que ganan plata, Anticipador.
  Plazo principal: gap y sector 20 ruedas; rebote, retroceso y pánico 63; anticipadores 5. Compra a la apertura del día siguiente.
  Medida: ganancia promedio de los casos menos la de cualquier día (sector: menos el papel típico de ese mismo día).
  Un caso por papel cada 20 ruedas. Solo días con volumen real (15 de las últimas 20 ruedas y el día de la compra).
Dos exámenes:
  CALENDARIO: las señales verdaderas se corren en el tiempo, todas juntas, todas las posiciones posibles. Conserva las rachas, las
    crisis y que los papeles se muevan juntos; rompe solo el vínculo señal -> lo que vino después. Es el principal.
  MEZCLA (el del artículo): los días se barajan (el mismo orden para todos los papeles), se rearma el precio y se buscan de nuevo las
    señales. Conserva la suba total y el movimiento conjunto de cada día. Solo papeles con los 10 años completos.
  p = de cada 100 historias al azar, cuántas dieron igual o mejor que la real. Con 8 reglas se corrige por mirar muchas (Holm).
Agregado DESPUÉS de la primera corrida (control de realismo, no para elegir el mejor número): "liquidas" = solo cuando el papel venía operando
  US$ 100.000 o más por día (promedio de 20 ruedas); "al_cierre" = comprar al cierre del día siguiente en vez de la apertura (la apertura de
  Yahoo para Buenos Aires no siempre es un precio que se pudo pagar). Se sacaron TECOD, TGN4D y TGSUD (ya están en dólares).
Solo fuentes públicas. Sin IOL, IA, base de la mesa ni secretos. Límite: solo papeles que hoy existen (sesgo de supervivencia).
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

COSTO = 1.2
R = np.random.default_rng(20261223)
OPC = {"entrada": "O", "monto": 0.0}  # se cambia solo para los controles de realismo
VARIANTES = {"liquidas": {"entrada": "O", "monto": 1e5}, "liquidas_al_cierre": {"entrada": "C", "monto": 1e5}}


def con_variantes(fn):
    """La ficha normal más las de los controles de realismo."""
    base = fn()
    for k, o in VARIANTES.items():
        antes = dict(OPC); OPC.update(o)
        try:
            v = fn()
            base[k] = {c: v[c] for c in ("casos", "papeles", "promedio", "mediana", "suben", "ventaja", "neto_costo", "primera_mitad", "segunda_mitad", "calendario")}
        except Exception as ex:
            base[k] = f"{type(ex).__name__}: {ex}"[:100]
        OPC.update(antes)
    return base


# ---------- panel ----------
def panel(series, calendario):
    """{O,H,L,C,V} de fechas x papeles; huecos dentro de la historia = precio anterior y volumen 0."""
    tks = sorted(series)
    d = {}
    for k, c in zip("OHLCV", "ohlcv"):
        d[k] = pd.DataFrame({t: pd.Series({x["fecha"]: x.get(c) or np.nan for x in series[t]}, dtype=float) for t in tks}).reindex(calendario)
    C = d["C"]
    salto = np.log(C / C.ffill().shift()).abs() > 1.1  # dato roto (división mal cargada): se descarta el papel hasta ahí
    for t in tks:
        malos = np.flatnonzero(salto[t].to_numpy())
        if len(malos):
            for k in d:
                d[k].iloc[: malos[-1] + 1, tks.index(t)] = np.nan
    C = d["C"].ffill()
    for k in "OHL":
        d[k] = d[k].where(d["C"].notna(), C)
        d[k] = d[k].fillna(C)
    d["V"] = d["V"].where(d["C"].notna(), 0).fillna(0).where(C.notna())
    d["C"] = C
    return {k: v.to_numpy(float) for k, v in d.items()}, tks


def rol(X, n, f):
    r = pd.DataFrame(X).rolling(n, min_periods=n)
    return getattr(r, f)().to_numpy()


def atras(X, n):
    Y = np.full_like(X, np.nan); Y[n:] = X[:-n]
    return Y


def futuro(P, h):
    """% de comprar a la apertura del día siguiente y vender al cierre h ruedas después de la señal. NaN si no se podía operar."""
    O, C, V = P[OPC["entrada"]], P["C"], P["V"]
    F = np.full_like(C, np.nan)
    F[:-h] = (C[h:] / O[1: len(O) - h + 1] - 1) * 100
    oper = np.zeros_like(C, bool); oper[:-1] = V[1:] > 0
    activo = rol((V > 0).astype(float), 20, "sum") >= 15
    if OPC["monto"]:
        activo &= rol(C * V, 20, "mean") >= OPC["monto"]
    return np.where(oper & activo, np.clip(F, -80, 150), np.nan)


# ---------- reglas (las mismas cuentas que la mesa, para todo el panel) ----------
def s_gap(P):
    O, H, L, C, V = (P[k] for k in "OHLCV")
    v20 = atras(rol(V, 20, "mean"), 1)
    with np.errstate(all="ignore"):
        s = (O / atras(C, 1) - 1 >= 0.04) & (V >= 2.5 * v20) & (v20 > 0) & ((C - L) / np.maximum(H - L, 1e-9) >= 0.5)
    s[:260] = False
    return s


def s_rebote(P):
    C = P["C"]
    return (C / rol(C, 60, "max") - 1 <= -0.30) & (C / atras(C, 20) - 1 <= -0.15)


def s_retroceso(P):
    C = P["C"]
    d = np.diff(C, axis=0, prepend=C[:1])
    em = lambda x: pd.DataFrame(x).ewm(span=27, adjust=False).mean().to_numpy()
    up, dn = em(np.maximum(d, 0)), em(np.maximum(-d, 0))
    with np.errstate(all="ignore"):
        r = 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))
    s = (C > rol(C, 200, "mean")) & (r < 30) & (atras(r, 1) >= 30)
    s[:220] = False
    return s


def s_panico(P):
    C, V = P["C"], P["V"]
    a = rol(V, 20, "mean"); b = atras(rol(V, 40, "mean"), 20)
    with np.errstate(all="ignore"):
        vr, r = a / b, C / atras(C, 20) - 1
    s = (r <= -0.10) & (r >= -0.60) & (vr >= 1.5) & (vr <= 10)
    s[:61] = False
    return s


def unicas(S, F, sep=20):
    """(día, papel) sin repetir el mismo papel antes de `sep` ruedas y con compra posible."""
    d, j = np.nonzero(S & np.isfinite(F))
    if not len(d):
        return d, j
    o = np.lexsort((d, j)); d, j = d[o], j[o]
    ok, ud, uj = np.zeros(len(d), bool), -99, -1
    for i in range(len(d)):
        if j[i] != uj or d[i] - ud >= sep:
            ok[i], ud, uj = True, d[i], j[i]
    return d[ok], j[ok]


# ---------- exámenes ----------
def calendario(d, j, F, ref, h, lo=0):
    """Todas las corridas posibles (dejando afuera las que quedan a menos de h ruedas de la verdadera)."""
    G = (F - ref)[lo:]
    T = len(G) - h  # las últimas h ruedas todavía no tienen final
    G, d = G[:T], d - lo
    m = d < T
    d, j = d[m], j[m]
    real = float(np.nanmean(G[d, j]))
    ks = np.arange(h, T - h)
    nulo = np.array([np.nanmean(G[(d + k) % T, j]) for k in ks])
    return real, nulo


def mezclar(P, orden):
    """Rearma el precio con los días barajados: cada día viaja entero (salto de apertura, recorrido y volumen relativo)."""
    O, H, L, C, V = (P[k] for k in "OHLCV")
    pc = atras(C, 1); vm = atras(rol(V, 20, "mean"), 1)
    ini = 21
    g, h, l, c = (np.log(x[ini:]) for x in (O / pc, H / O, L / O, C / O))
    rv = np.where(vm[ini:] > 0, V[ini:] / np.where(vm[ini:] > 0, vm[ini:], 1), 0)
    g, h, l, c, rv = (x[orden] for x in (g, h, l, c, rv))
    lc = np.cumsum(g + c, axis=0)
    lo = np.vstack([np.zeros((1, C.shape[1])), lc[:-1]]) + g
    return {"O": np.exp(lo), "H": np.exp(lo + h), "L": np.exp(lo + l), "C": np.exp(lc), "V": rv}


def medir(P, regla, h, ref_dia=False):
    F = futuro(P, h)
    d, j = regla(P) if ref_dia else unicas(regla(P), F)
    if ref_dia:
        ok = np.isfinite(F[d, j]); d, j = d[ok], j[ok]
    if len(d) < 5:
        return np.nan, len(d)
    base = np.nanmedian(F, axis=1)[d] if ref_dia else np.nanmean(F)
    return float(np.mean(F[d, j] - base)), len(d)


def ficha(nombre, d, j, F, ref, h, fechas, lo=0):
    r = F[d, j]; x = r - (ref[d, 0] if isinstance(ref, np.ndarray) else ref)
    real, nulo = calendario(d, j, F, ref, h, lo)
    a = np.array([fechas[k][:4] for k in d])
    por = {y: [int((a == y).sum()), round(float(x[a == y].mean()), 1)] for y in sorted(set(a))}
    med = len(fechas) // 2 if not lo else (lo + len(fechas)) // 2
    return {"regla": nombre, "plazo": h, "casos": len(d), "papeles": len(set(j)), "fechas_distintas": len(set(d)), "promedio": round(float(r.mean()), 2),
            "mediana": round(float(np.median(r)), 2), "suben": round(float((r > 0).mean() * 100), 1),
            "ventaja": round(float(x.mean()), 2), "ventaja_sin_5_mejores": round(float(np.sort(x)[:-5].mean()), 2) if len(x) > 20 else None,
            "neto_costo": round(float(r.mean()) - COSTO, 2),
            "primera_mitad": round(float(x[d < med].mean()), 2) if (d < med).any() else None,
            "segunda_mitad": round(float(x[d >= med].mean()), 2) if (d >= med).any() else None, "por_anio": por,
            "calendario": {"p": round(float((1 + (nulo >= real).sum()) / (1 + len(nulo))), 4), "corridas": len(nulo),
                           "azar_p95": round(float(np.percentile(nulo, 95)), 2), "azar_media": round(float(nulo.mean()), 2)}}


def examen_mezcla(P, reglas, n, extra=None):
    """reglas: {nombre: (fn, plazo, ref_dia)}. Devuelve {nombre: {real, p, casos_azar}} en papeles con historia completa."""
    llenos = np.isfinite(P["C"][:22]).all(0) & ((P["V"][21:] > 0).mean(0) > 0.9)
    Q = {k: v[:, llenos] for k, v in P.items()}
    out, T = {}, len(Q["C"]) - 21
    real = {k: medir(mezclar(Q, np.arange(T)), f(llenos), h, r) for k, (f, h, r) in reglas.items()}
    azar = {k: [] for k in reglas}
    for _ in range(n):
        o = R.permutation(T)
        if extra: extra(o)
        M = mezclar(Q, o)
        for k, (f, h, r) in reglas.items():
            azar[k].append(medir(M, f(llenos), h, r))
    if extra: extra(np.arange(T))
    for k in reglas:
        z = np.array([a for a, _ in azar[k]], float); z = z[np.isfinite(z)]
        v, c = real[k]
        out[k] = {"papeles": int(llenos.sum()), "ventaja": None if np.isnan(v) else round(v, 2), "casos": c, "casos_azar": round(float(np.mean([c_ for _, c_ in azar[k]])), 0),
                  "mezclas": len(z), "p": round(float((1 + (z >= v).sum()) / (1 + len(z))), 4) if len(z) and not np.isnan(v) else None,
                  "azar_p95": round(float(np.percentile(z, 95)), 2) if len(z) else None}
    return out


# ---------- anticipadores: aprenden con el 70% y se examinan en el 30% final (como en la mesa) ----------
def examen_modelo(nombre, series, entrenar, tks, fechas, P):
    from mesa.agentes import anticipo as A
    memo = {}
    def rasgos_fn(f, i, cx, tk):
        x = A.rasgos(f[max(0, i - 80): i + 1], min(i, 80), cx) if i >= 80 else A.rasgos(f, i, cx)
        if x is not None: memo[(f[i]["fecha"], tk)] = x
        return x
    m = entrenar(rasgos_fn)
    if not m.get("w"):
        return {"regla": nombre, "sin": m.get("motivo")}
    ks = sorted(memo); corte = ks[int(len(ks) * 0.7)][0]
    ks = [k for k in ks if k[0] >= corte]
    Z = np.clip((np.array([memo[k] for k in ks]) - m["mu"]) / np.array(m["sd"]), -6, 6)
    s = np.hstack([np.ones((len(Z), 1)), Z, Z ** 2]) @ np.array(m["w"])
    um = np.sort(s)[-max(20, len(s) // 10)]
    pos, col = {f: i for i, f in enumerate(fechas)}, {t: i for i, t in enumerate(tks)}
    S = [(pos[f], col[t]) for (f, t), v in zip(ks, s) if v >= um and f in pos and t in col]
    d0, j0 = np.array(S).T
    lo = pos[min(f for f, _ in ks if f in pos)]
    def una():
        F = futuro(P, 5); ok = np.isfinite(F[d0, j0])
        return ficha(nombre, d0[ok], j0[ok], F, float(np.nanmean(F[lo:])), 5, fechas, lo)
    r = con_variantes(una)
    return {**r, "examen_desde": corte, "prueba_mesa": m["prueba"], "activo_10a": m["activo"]}


def holm(xs):
    o = sorted((x for x in xs if x.get("calendario")), key=lambda x: x["calendario"]["p"])
    m, tope = 8, 0.0
    for i, x in enumerate(o):
        tope = max(tope, min(1.0, x["calendario"]["p"] * (m - i)))
        x["calendario"]["p_corregida"] = round(tope, 4)


# ---------- datos ----------
def bajar(tks, suf=""):
    from mesa.datos import gratis
    with ThreadPoolExecutor(6) as ex:
        return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-") + suf, "10y"), tks)) if len(v) > 320}


def universo(grupo):
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.posiciones import APALANCADOS
    from mesa.agentes.fundamentos import NO_EMPRESA
    from mesa.datos.gratis import _S
    u = {"acciones": "arg_stocks", "cedears": "arg_cedears"}[grupo]
    xs = {str(x["symbol"]).upper() for x in _S.get(f"https://data912.com/live/{u}", timeout=30).json()}
    if grupo == "cedears":
        xs = {t for t in xs if t.isalpha() and not (t[-1] in "DCB" and t[:-1] in xs)} - COBERTURAS - APALANCADOS - NO_EMPRESA
    else:
        xs = {t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"}
    return sorted(xs)


def correr_arg(n):
    from mesa.agentes import anticipadores as AA
    uni = universo("acciones")
    acc, merv, rp, ccl = AA.datos_arg(uni, 10)
    cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
    fechas = sorted(cu[cu >= len(acc) * 0.4].index)
    P, tks = panel(acc, fechas)
    out = []
    reglas = {"rebote": (s_rebote, 63), "retroceso": (s_retroceso, 63), "panico_arg": (s_panico, 63)}
    for k, (f, h) in reglas.items():
        def una(k=k, f=f, h=h):
            F = futuro(P, h); d, j = unicas(f(P), F)
            return ficha(k, d, j, F, float(np.nanmean(F)), h, fechas)
        out.append(con_variantes(una))
    out.append(examen_modelo("anticipador_arg", acc, lambda rf: AA.entrenar_arg(acc, merv, rp, ccl, rasgos_fn=rf), tks, fechas, P))
    mz = examen_mezcla(P, {k: ((lambda ll, f=f: f), h, False) for k, (f, h) in reglas.items()}, n)
    return {"papeles": tks, "desde": fechas[0], "hasta": fechas[-1], "ruedas": len(fechas), "reglas": out, "mezcla": mz}


def correr_cedears(n):
    from mesa.agentes import anticipo as A, fundamentos as FU, ganancia12m as G
    from mesa.agentes.profesionales import ETF_SECTOR
    from mesa.datos import gratis
    ser = bajar(universo("cedears"))
    spy = bajar(["SPY"])["SPY"]; fechas = [x["fecha"] for x in spy]
    P, tks = panel(ser, fechas)
    etfs = sorted(set(ETF_SECTOR.values())); E, et = panel(bajar(etfs), fechas)
    import requests
    from mesa.agentes.profesionales import UA
    sec, pend = {}, list(tks)
    for vuelta in range(4):  # de a uno y con pausa: en la primera corrida Nasdaq cortó la conexión
        for t in list(pend):
            try:
                x = requests.get(f"https://api.nasdaq.com/api/company/{t}/company-profile", headers=UA, timeout=12).json()
                sec[t] = ETF_SECTOR.get((((x.get("data") or {}).get("Sector") or {}).get("value")) or ""); pend.remove(t)
            except Exception as e_:
                if len(pend) > 340: print("nasdaq", t, type(e_).__name__)
                if vuelta == 0 and len(sec) == 0 and tks.index(t) > 8: break
            time.sleep(0.15)
        time.sleep(5)
    fuente = "nasdaq"
    if sum(1 for v in sec.values() if v) < 150:  # plan B: rubro (SIC) que cada empresa declara a la SEC, llevado al ETF de su sector
        fuente = "SEC (rubro SIC)"; ck = FU._ciks()
        def etf_sic(n):
            for a, b, e in ((3570, 3579, "XLK"), (3661, 3679, "XLK"), (7370, 7374, "XLK"), (3820, 3829, "XLK"), (2830, 2836, "XLV"), (3840, 3851, "XLV"), (8000, 8099, "XLV"),
                            (6320, 6324, "XLV"), (6798, 6798, "XLRE"), (6500, 6599, "XLRE"), (6000, 6799, "XLF"), (1300, 1389, "XLE"), (2900, 2999, "XLE"), (1200, 1299, "XLE"),
                            (4900, 4999, "XLU"), (4800, 4899, "XLC"), (2700, 2799, "XLC"), (7800, 7999, "XLC"), (1000, 1499, "XLB"), (2600, 2699, "XLB"), (2800, 2829, "XLB"),
                            (2860, 2899, "XLB"), (3200, 3399, "XLB"), (2000, 2199, "XLP"), (2840, 2844, "XLP"), (5400, 5499, "XLP"), (5140, 5149, "XLP"), (5331, 5331, "XLP"),
                            (5912, 5912, "XLP"), (3710, 3716, "XLY"), (5200, 5999, "XLY"), (7000, 7099, "XLY"), (2300, 2399, "XLY"), (3000, 3199, "XLY"), (3400, 4799, "XLI")):
                if a <= n <= b: return e
        for t in tks:
            if t not in ck: continue
            try: sec[t] = etf_sic(int(gratis._S.get(f"https://data.sec.gov/submissions/CIK{ck[t]}.json", headers=FU.H, timeout=30).json().get("sic") or 0))
            except Exception as e_: print("sic", t, type(e_).__name__)
            time.sleep(0.15)
    Ec = [E["C"]]
    def sector(cols):
        ts = [t for t, c in zip(tks, cols) if c]
        def fn(Q):
            C = Ec[0]; off = len(C) - len(Q["C"]); C = C[off:]
            r = C / atras(C, 63) - 1; dd, jj = [], []
            for i in range(84, len(C), 21):
                if np.isfinite(r[i]).sum() < 6: continue
                lid = {et[k] for k in np.argsort(-np.nan_to_num(r[i], nan=-9))[:3]}
                for j, t in enumerate(ts):
                    if sec.get(t) in lid: dd.append(i); jj.append(j)
            return np.array(dd, int), np.array(jj, int)
        return fn
    todos = np.ones(len(tks), bool); out = []
    for h in (20, 60):
        def g(h=h):
            F = futuro(P, h); d, j = unicas(s_gap(P), F)
            return ficha("gap" if h == 20 else "gap_60", d, j, F, float(np.nanmean(F)), h, fechas)
        def sc(h=h):
            F = futuro(P, h); d, j = sector(todos)(P); ok = np.isfinite(F[d, j])
            return ficha("sector" if h == 20 else "sector_60", d[ok], j[ok], F, np.nanmedian(F, axis=1)[:, None], h, fechas)
        out += [con_variantes(g), con_variantes(sc)]
    F = futuro(P, 63); d, j = unicas(s_panico(P), F)
    out.append(ficha("panico_ced_sin_filtro", d, j, F, float(np.nanmean(F)), 63, fechas))
    cik, sg = FU._ciks(), {}
    def baja(t):
        time.sleep(0.35)
        try: return t, FU.hechos(cik[t])["facts"].get("us-gaap", {})
        except Exception: return t, None
    with ThreadPoolExecutor(3) as ex:
        sg = dict(ex.map(baja, [tks[c] for c in sorted(set(j)) if tks[c] in cik]))
    def eps(a, b):
        g = sg.get(tks[b])
        e = G.calcular(g, fechas[a]) if g else None
        return e["eps"] if e else np.nan
    e = np.array([eps(a, b) for a, b in zip(d, j)])
    for nom, m in (("panico_ced_gana", e > 0), ("panico_ced_pierde", e < 0)):
        if m.sum() >= 20:
            def pn(nom=nom, m=m):
                F = futuro(P, 63); a, b = d[m], j[m]; ok = np.isfinite(F[a, b])
                return ficha(nom, a[ok], b[ok], F, float(np.nanmean(F)), 63, fechas)
            out.append(con_variantes(pn))
    ct = {k: dict(gratis.yahoo(s, "10y")) for k, s in (("spy", "SPY"), ("vix", "^VIX"), ("btc", "BTC-USD"))}
    out.append(examen_modelo("anticipador", ser, lambda rf: A.entrenar(ser, ct["spy"], ct["vix"], ct["btc"], rasgos_fn=rf), tks, fechas, P))
    def extra(o):  # los sectores se barajan con el mismo orden de días que los papeles
        r = np.diff(np.log(E["C"]), axis=0)[20:]
        Ec[0] = np.exp(np.cumsum(np.nan_to_num(r[o]), axis=0))
    extra(np.arange(len(fechas) - 21))
    mz = examen_mezcla(P, {"gap": ((lambda ll: s_gap), 20, False), "gap_60": ((lambda ll: s_gap), 60, False), "sector": (sector, 20, True),
                           "sector_60": (sector, 60, True), "panico_ced_sin_filtro": ((lambda ll: s_panico), 63, False)}, n, extra)
    return {"papeles": tks, "fuente_sector": fuente, "sectores": {t: sec.get(t) for t in tks}, "sin_sector": sum(1 for t in tks if not sec.get(t)), "desde": fechas[0], "hasta": fechas[-1], "ruedas": len(fechas), "reglas": out, "mezcla": mz}


if __name__ == "__main__":
    cual, n = sys.argv[1], int(sys.argv[2])
    t0 = time.time(); r = {"arg": correr_arg, "cedears": correr_cedears}[cual](n); r["segundos"] = round(time.time() - t0)
    json.dump(r, open(f"resultado_permutacion_{cual}.json", "w"), ensure_ascii=False, indent=1, default=float)
    print(r["segundos"], len(r["papeles"]))
