"""01/01/2027 (Clau, a partir de un tweet que desarmó el paper de oro "Forecast-to-Fill"): ¿alguna regla de la mesa gana solo porque la prueba
"compra" a un precio que ya pasó? SOLO PRUEBA, fuentes públicas, sin IOL, IA, secretos ni base de la mesa. NO mezclar en main.
Definido ANTES de mirar resultados.

PARTE A. Las mismas compras de cada regla que hoy puede originar una propuesta, con la misma fecha de venta, entrando a cinco precios:
  trampa = cierre ANTERIOR a la señal (se anota la suba del día de la señal: el error del paper) · cierre = cierre de la señal ·
  apertura = apertura siguiente · cierre1 = cierre siguiente · cierre2 = cierre de dos ruedas después.
  Real: CEDEARs = apertura; argentinas = cierre1 (la apertura de Yahoo en Buenos Aires no siempre se pudo pagar).
  Ventaja = la compra menos el promedio del grupo comprado al mismo precio y vendido el mismo día. Comisión 1,2%.
  VARA: la regla DEPENDE del precio que ya pasó si, al pasar de "cierre" a la entrada real, su ventaja baja 0,5 puntos o más con t >= 2 (por trimestres),
  o si la ganancia neta pasa de positiva a negativa.
  Controles: "azar" no tiene que depender; "subio5" (subió 5% ese día) tiene que mostrar la trampa (ventaja de trampa mucho mayor que la real).
PARTE B. Las funciones de la mesa que entrenan o habilitan, tal cual, con la entrada que usan hoy y con la entrada siguiente. ¿Cambia alguna decisión?
  Cazador, Anticipador ARG y Mundo (ya entran al día siguiente: se muestra cuánto inflaría no hacerlo), Wall Street, Técnico e Historiador (peso del voto)
  y la historia de pánicos y rebotes (qué grupos se pueden proponer).
PARTE C. Anticipador Mundo: nunca pasó por el examen de futuro. Se recalculan sus datos con la historia cortada en cada fecha: tienen que dar igual.
Límites: solo papeles que hoy existen; sin alarmas, filtros de Riesgo ni votos del Comité. Profesionales (consenso) no tiene historia para rehacerlo.
  El universo es el público de data912, no el panel de la mesa. Técnico e Historiador: 2 años en pesos, de Yahoo.
"""
import os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esceptico as E
import probar_permutacion as PP
from esceptico import p

ENT = ("trampa", "cierre", "apertura", "cierre1", "cierre2")
CI = E.CI


def precios_entrada(M):
    return {"trampa": M.C.shift(1), "cierre": M.C, "apertura": M.O.shift(-1), "cierre1": M.C.shift(-1), "cierre2": M.C.shift(-2)}


def parte_a(nombre, M, S, h, real, desde=E.INI):
    S = S.reindex(index=M.cal, columns=M.tks).fillna(False).astype(bool)
    R = {k: ((M.C.shift(-h) / e - 1) * 100).where(M.ok) for k, e in precios_entrada(M).items()}
    co = E.compras(S, R[real], h, desde)
    d, j = np.array([x[0] for x in co], int), np.array([x[1] for x in co], int)
    if len(d):
        bien = np.all([np.isfinite(R[k].to_numpy()[d, j]) for k in ENT], axis=0); d, j = d[bien], j[bien]
    if len(d) < 20: return p("@A", regla=nombre, compras=len(d), sin="menos de 20 compras")
    f = [M.cal[i] for i in d]; neto, ven = {}, {}
    for k in ENT:
        x = R[k].to_numpy()[d, j]; neto[k] = x - CI; ven[k] = x - R[k].mean(axis=1).to_numpy()[d]
    m = lambda z: round(float(np.mean(z)), 2)
    dif = ven["cierre"] - ven[real]; tr = ven["trampa"] - ven[real]; t = E.t_trim(dif, f)[0]
    cambia = bool(m(neto["cierre"]) > 0 >= m(neto[real]))
    p("@A", regla=nombre, plazo=h, compras=len(d), real=real, neto={k: m(neto[k]) for k in ENT}, ventaja={k: m(ven[k]) for k in ENT},
      infla_trampa=m(tr), t_trampa=E.t_trim(tr, f)[0], infla_cierre=m(dif), t_cierre=t, t_ventaja_real=E.t_trim(ven[real], f)[0],
      depende=bool((m(dif) >= .5 and (t or 0) >= 2) or cambia), cambia_signo=cambia)


def en_velas(v):
    return [dict(fecha=f, o=a, h=b, l=c_, c=e, v=q) for f, a, b, c_, e, q in v.reset_index().itertuples(index=False)]


def intenta(nombre, fn):
    t0 = time.time()
    try: fn()
    except Exception as ex: p("@ERROR", parte=nombre, error=f"{type(ex).__name__}: {ex}"[:300]); traceback.print_exc()
    print("segundos", nombre, round(time.time() - t0), flush=True)


class Alm:
    """Base de mentira: solo sirve el universo público. No guarda nada."""
    def __init__(s, pan): s.d = {"ui/panel": {"titulos": pan}}
    def get(s, k, *a): return s.d.get(k)
    def put(s, k, v): s.d[k] = v


def cedears():
    from mesa.agentes import anticipadores as AA, ganadores as GA, profesionales as PR, wallstreet as WS
    from mesa.datos import gratis
    from mesa.nucleo.calibracion import _sumar, banda, factor
    uni = PP.universo("cedears"); D = {t: E.sin_rotos(v) for t, v in E.varias(uni).items()}; D = {t: v for t, v in D.items() if len(v) > 300}
    spy = E.velas("SPY"); cal = list(spy.index); M = E.Mercado(D, cal, "open", 0)
    fr = pd.DataFrame({t: v["close"] / v["close"].shift(126) - 1 for t, v in D.items()}).reindex(cal).rank(axis=1, pct=True); S = {}
    for t, v in D.items():
        for k, s in {**E.sig_cazador(v, fr[t]), **E.sig_historia(v), **E.sig_caidas(v), "subio5": v["close"] / v["close"].shift(1) - 1 >= .05}.items(): S.setdefault(k, {})[t] = s
    S = {k: pd.DataFrame(x) for k, x in S.items()}; ix = lambda q: E.velas(q)["close"].reindex(cal).ffill()
    vx, tn = ix("^VIX"), ix("^TNX"); S["wallstreet"] = E.sig_wallstreet(M.C, spy["close"], vx, tn)
    p("@I", grupo="cedears", papeles=len(D), desde=cal[0], hasta=cal[-1])
    for k in ("cazador_gap", "cazador_maximo52", "cazador_tendencia", "cazador_contraccion"):
        for h in (20, 60): parte_a(f"{k}@{h}", M, S[k], h, "apertura")
    parte_a("wallstreet", M, S["wallstreet"], 60, "apertura"); parte_a("historia_acompana", M, S["historia_acompana"], 40, "apertura")
    intenta("panico_gana", lambda: parte_a("panico_gana", M, E.con_ganancia(S["panico"], M), 63, "apertura"))
    parte_a("control azar", M, pd.DataFrame(E.RNG.random(M.C.shape) < .01, cal, M.tks), 20, "apertura"); parte_a("control subio5", M, S["subio5"], 20, "apertura")
    hoy5 = f"{int(cal[-1][:4]) - 5}{cal[-1][4:]}"; V = {t: z for t, v in D.items() if len(z := en_velas(v[v.index >= hoy5])) > 300}

    def caza():
        for r in (True, False):
            x = GA.entrenar(V, realista=r)
            p("@B", regla="cazador", entrada="siguiente (la de hoy)" if r else "cierre de la señal",
              estrategias={k: {"activa": z["activa"], "plazo": z["plazo"], "exceso": {h: q["exceso"] for h, q in z["horizontes"].items()}} for k, z in x["estrategias"].items()})
    intenta("cazador", caza)

    def wall():
        pr = {t: [[x["fecha"], x["c"]] for x in v] for t, v in V.items()}; corta = lambda s: [[f, x] for f, x in s.items() if f >= hoy5]
        ind = {"SPY": corta(spy["close"]), "^VIX": corta(vx), "^TNX": corta(tn)}
        for e in WS.SECTORES: ind[e] = corta(ix(e).dropna())
        reg = []; o = WS.entrenar({"indices": ind, "precios": pr}, registro=reg)["wallstreet"]["total"]; pos = {t: {x["fecha"]: i for i, x in enumerate(v)} for t, v in V.items()}
        for nom, en in (("cierre (la de hoy)", lambda v, i: v[i]["c"]), ("apertura siguiente", lambda v, i: v[i + 1]["o"]), ("cierre siguiente", lambda v, i: v[i + 1]["c"])):
            tot, ba, com = {}, {}, {}
            for t, f, _, z in reg:
                i = pos[t].get(f)
                if i is None or i + 60 >= len(V[t]): continue
                s = 1 if z > 0 else -1; r = (V[t][i + 60]["c"] / en(V[t], i) - 1) * 100 * s
                _sumar(tot, r, abs(z)); _sumar(ba.setdefault(banda(abs(z)), {}), r, abs(z))
                if s > 0: _sumar(com, r, abs(z))
            p("@B", regla="wallstreet", entrada=nom, casos=tot["casos"], acierto=round(tot["aciertos"] / tot["casos"] * 100, 1), promedio=round(tot["suma_ret"] / tot["casos"], 2), factor=factor(tot),
              factor_por_fuerza={b: factor(x) for b, x in ba.items()}, compras=com["casos"], promedio_compras=round(com["suma_ret"] / com["casos"], 2), casos_mesa=o["casos"])
    intenta("wallstreet", wall)

    def mundo():
        sec = {}
        with ThreadPoolExecutor(6) as ex: sec = {t: PR.ETF_SECTOR.get(s or "") for t, s in zip(V, ex.map(lambda t: PR.sector_de(t), V))}
        sec = {t: s for t, s in sec.items() if s}; di = lambda q: {f: c for f, c in gratis.yahoo(q, "5y")}
        sp, vi, bt = di("SPY"), di("^VIX"), di("BTC-USD"); g = {k: di(q) for k, q in AA.GLOBALES.items()}; et = {e: di(e) for e in PR.NOMBRE_SECTOR}
        p("@I", mundo_papeles=len(V), con_sector=len(sec), series={k: len(x) for k, x in {**g, "SPY": sp, "VIX": vi, "BTC": bt}.items()})
        for r in (True, False):
            x = AA.entrenar_mundo(V, sp, vi, bt, g, sec, et, realista=r)
            p("@B", regla="anticipador_mundo", entrada="siguiente (la de hoy)" if r else "cierre de la señal", activo=x["activo"], prueba=x.get("prueba"), base=x.get("base"))
        R = np.random.default_rng(1); o = lambda s: dict(sorted(s.items())); mal = tot = 0
        ctx = AA._ctx_mundo({k: o(x) for k, x in g.items()}, o(sp), o(vi), o(bt)); ras = AA._rasgos_mundo(sec, {k: o(x) for k, x in et.items()}, o(sp))
        for t in R.choice(list(V), 60, replace=False):
            for i in R.integers(61, len(V[t]) - 6, 5):
                i = int(i); fe = V[t][i]["fecha"]; co = lambda s: {f: x for f, x in o(s).items() if f <= fe}; AA._CLAVES.clear()
                a = ras(V[t], i, ctx(fe), t); AA._CLAVES.clear(); es = {k: co(x) for k, x in et.items()}; sc = co(sp); gl = {k: co(x) for k, x in g.items()}
                b = AA._rasgos_mundo(sec, es, sc)(V[t][:i + 1], i, AA._ctx_mundo(gl, sc, co(vi), co(bt))(fe), t); tot += 1; mal += not np.allclose(a, b)
        p("@C", regla="anticipador_mundo", comparados=tot, distintos=mal, mira_futuro=mal > 0)
    intenta("mundo", mundo)


def argentinas():
    from mesa.agentes import anticipadores as AA
    uni = PP.universo("acciones"); B = {t: E.sin_rotos(v) for t, v in E.varias(uni, ".BA").items()}
    ser = lambda u, c: {x["fecha"]: float(x[c]) for x in E.baja_json("https://api.argentinadatos.com/v1/" + u) if x.get(c) is not None and x["fecha"] >= "2016-12-01"}
    ccl, rp = ser("cotizaciones/dolares/contadoconliqui", "venta"), ser("finanzas/indices/riesgo-pais", "valor"); cs = pd.Series(ccl).sort_index()
    def usd(v):
        k = cs.reindex(cs.index.union(v.index)).ffill().reindex(v.index); x = v.copy()
        for q in ("open", "high", "low", "close"): x[q] = v[q] / k
        return x[k.notna()]
    D = {t: usd(v) for t, v in B.items()}; D = {t: v for t, v in D.items() if len(v) > 300}
    cu = pd.Series([f for v in D.values() for f in v.index]).value_counts(); cal = sorted(cu[cu >= .4 * len(D)].index)
    M = E.Mercado(D, cal, "close", 1e5); merv = dict(usd(E.velas("%5EMERV"))["close"]); S = {}
    for t, v in D.items():
        for k, s in {**E.sig_caidas(v), "subio5": v["close"] / v["close"].shift(1) - 1 >= .05}.items(): S.setdefault(k, {})[t] = s
    for t, v in B.items():
        if t in D: S.setdefault("historia_acompana", {})[t] = E.sig_historia(v)["historia_acompana"]  # en pesos, como la mesa
    S = {k: pd.DataFrame(x) for k, x in S.items()}; p("@I", grupo="argentinas", papeles=len(D), desde=cal[0], hasta=cal[-1], merval_hasta=max(merv))
    parte_a("anticipador_arg", M, E.sig_anticipador(D, merv, rp, ccl, cal), 20, "cierre1", 750)
    for k, h in (("rebote", 63), ("panico", 63), ("retroceso", 63), ("historia_acompana", 40)): parte_a(k, M, S[k], h, "cierre1")
    parte_a("control azar", M, pd.DataFrame(E.RNG.random(M.C.shape) < .02, cal, M.tks), 20, "cierre1"); parte_a("control subio5", M, S["subio5"], 20, "cierre1")

    def anti():
        V = {t: en_velas(v) for t, v in D.items()}
        for hz, me in ((20, 12.0), (5, 5.0)):
            for r in (True, False):
                x = AA.entrenar_arg(V, merv, rp, ccl, realista=r, horizonte=hz, meta=me)
                p("@B", regla=f"anticipador_arg a {hz}", entrada="siguiente (la de hoy)" if r else "cierre de la señal", activo=x["activo"], prueba=x.get("prueba"))
    intenta("anticipador_arg", anti)


def pesos():
    """Técnico e Historiador en pesos, con la función de la mesa. Mismo registro de opiniones, medido con las dos entradas."""
    from mesa.nucleo import calibracion as CA
    for g, u in (("acciones", "acciones"), ("cedears", "cedears")):
        with ThreadPoolExecutor(6) as ex: cr = dict(zip(us := PP.universo(u), ex.map(lambda t: E.velas(t + ".BA"), us)))
        ser = {t: [dict(fecha=f, cierre=x.close, maximo=x.high, minimo=x.low, apertura=x.open, volumen=x.volume) for f, x in E.sin_rotos(v).iloc[-480:].iterrows()] for t, v in cr.items() if v is not None and len(v) > 320}
        ser = {t: v for t, v in ser.items() if sum(x["volumen"] > 0 for x in v) >= .7 * len(v)}; reg = []
        CA.entrenar_con_historia(ser, {t: g for t in ser}, {}, registro=reg); pos = {t: {x["fecha"]: i for i, x in enumerate(v)} for t, v in ser.items()}
        for nom, q in (("cierre (la de hoy)", 0), ("cierre siguiente", 1)):
            st, ba = {}, {}
            for t, f, ag, z in reg:
                i = pos[t][f]; s = 1 if z > 0 else -1; r = (ser[t][i + 10]["cierre"] / ser[t][i + q]["cierre"] - 1) * 100 * s
                CA._sumar(st.setdefault(ag, {}), r, abs(z)); CA._sumar(ba.setdefault(ag, {}).setdefault(CA.banda(abs(z)), {}), r, abs(z))
            p("@B", regla="pesos del voto " + g, entrada=nom, papeles=len(ser), agentes={a: {"casos": x["casos"], "acierto": round(x["aciertos"] / x["casos"] * 100, 1), "promedio": round(x["suma_ret"] / x["casos"], 2), "factor": CA.factor(x),
              "por_fuerza": {b: CA.factor(y) for b, y in ba[a].items()}} for a, x in st.items()})


def panicos():
    """La tabla que decide qué pánicos y rebotes se pueden proponer, armada con la función de la mesa. Cambia solo el precio de compra."""
    from mesa.agentes import panico_historia as PH
    pan = {t: [0, 0, 0, 0, g] for g in ("cedears", "acciones") for t in PP.universo(g)}; orig = PH.resultado; sig = []
    def siguiente(c, h, lo, i, ind=None, fs=None, fe=None):
        a = orig(c, h, lo, i, ind, fs, fe)
        if a is None: return None
        e = c[i + 1]; ret = (c[i + PH.PLAZO] / e - 1) * 100 - PH.COM
        ts = next((k for k in range(i + 2, i + PH.PLAZO + 1) if lo[k] <= e * PH.STOP), None); to = next((k for k in range(i + 2, i + PH.PLAZO + 1) if h[k] >= e * PH.OBJ), None)
        vs = a["vs"]; vs = None if vs is None else round(vs - a["ret"] + ret, 2)
        return {**a, "ret2": round(ret, 2), "vs2": vs, "stop2": ts is not None and (to is None or ts <= to), "obj2": to is not None and (ts is None or to < ts)}
    PH.resultado = siguiente; base = {}; res0 = PH.resumir
    def resumir(l, *a):  # armar() resume la comparación "cualquier momento": se guarda para repetirla con la otra entrada
        if l and "tipo" not in l[0]: base[len(base)] = l
        return res0(l, *a)
    PH.resumir = resumir; g, _ = PH.armar(Alm(pan), date.today()); PH.resumir = res0; PH.resultado = orig
    b0 = dict(zip(g["base"], base.values())); otra = lambda l: [{**x, "ret": x["ret2"], "vs": x["vs2"], "stop": x["stop2"], "obj": x["obj2"]} for x in l]
    p("@I", panicos=len(g["casos"]), base={m: len(l) for m, l in b0.items()}); gr = {}
    for x in g["casos"]: gr.setdefault(tuple(str(x.get(k)) for k in PH.ORDEN), []).append(x)
    b1 = {m: res0(otra(l)) for m, l in b0.items()}; cam = 0
    for k, l in sorted(gr.items()):
        if len(l) < PH.MIN_CASOS: continue
        s0, s1 = res0(l), res0(otra(l)); v0, v1 = PH.ventaja(s0, g["base"][k[0]]), PH.ventaja(s1, b1[k[0]]); cam += v0[0] != v1[0]; q = ("casos", "mediana", "promedio", "stop", "mitad1", "mitad2")
        p("@P", grupo=" / ".join(k), hoy={z: s0[z] for z in q}, siguiente={z: s1[z] for z in q}, se_propone_hoy=v0[0], se_propondria=v1[0], motivo=v1[1])
    q = ("casos", "mediana", "promedio", "stop"); p("@P", cualquier_momento={m: {"hoy": {z: g["base"][m][z] for z in q}, "siguiente": {z: b1[m][z] for z in q}} for m in b1}, grupos_que_cambian=cam)


if __name__ == "__main__":
    intenta(sys.argv[1], {"cedears": cedears, "argentinas": argentinas, "pesos": pesos, "panicos": panicos}[sys.argv[1]])
