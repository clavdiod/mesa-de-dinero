"""26/12/2026 (pedido de Clau, a partir de una guía de un tweet): cuatro controles para las reglas que hoy pueden originar una compra.
SOLO PRUEBA, solo fuentes públicas: sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados:
  Reglas ARG (dólares CCL): rebote, retroceso, pánico (63 ruedas); Anticipador ARG (20, reentrenado cada año solo con el pasado);
    Técnico quiebre y Técnico soporte (10); Historiador (10); "La historia acompaña" (40).
  Reglas CEDEAR (precio de EE.UU. en dólares): Cazador tendencia, máximo 52, gap y contracción (20); Wall Street (60); pánico en empresas que
    ganan plata (63); Técnico quiebre y soporte (10); Historiador (10); "La historia acompaña" (40).
  Compra al día siguiente de la señal: CEDEARs a la apertura; ARG al cierre (la apertura de Yahoo en Buenos Aires no siempre se pudo pagar).
  Salida por plazo. No se repite un papel mientras sigue abierto. ARG: solo papeles que operaban US$ 100.000 o más por día.
  Cartera: partes iguales, tope 25% por papel, lo que sobra en efectivo a 0%. Comisión 1,2% ida y vuelta.
  Primer tramo = 70% inicial; tramo final = 30% (una compra del primero que cierra en el segundo se descarta).
Controles:
  1 SUERTE: Sharpe neto del primer tramo > raíz(2 ln(200) / años). 200 = reglas y variantes que la mesa probó, a ojo (87 scripts de prueba).
    "aguanta" = cuántas variantes harían falta para que ese Sharpe sea suerte.
  2 FINAL: ganancia neta promedio por compra y Sharpe del tramo final, los dos arriba de 0.
  3 COSTO DOBLE: la ganancia promedio del tramo final sigue arriba de 0 pagando 2,4%.
  4 MANTENER: en el tramo final, la compra (con comisión) le gana al promedio de su grupo en las mismas ruedas (sin comisión).
Testigos: "azar" (compras sorteadas) no tiene que pasar; "tramposa" (mira el futuro) sí.
Agregado DESPUÉS de la primera corrida (para entender, no cambia el veredicto): "momento" = cuánto rindió el GRUPO entero en los días de señal contra
  un día cualquiera (si la regla elige bien el día y no el papel, la ventaja está acá); y variantes del Anticipador ARG (apertura, sin filtro de
  liquidez, umbral del 10% más alto del propio año como en el examen de la mesa) y del Cazador a 60 ruedas.
Límites: el tramo final NO es virgen (la mesa ya eligió estas reglas mirando toda la historia); solo papeles que hoy existen; no incluye alarma,
  objetivo, filtros de Riesgo, noticias ni votos del Comité. No se pueden rehacer: Profesionales (consenso e insiders) y CEDEAR barato por dólar.
"""
import ctypes, json, math, os, subprocess, sys, tempfile, time
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

COSTO, N_PRUEBAS, TOPE, INI = 1.2, 200, 4, 260

_C = r"""
void parecidos(const double*x,int T,int L,int*casos,double*s10,double*p10,double*s20,double*p20){
  /* igual que calc.patrones_parecidos(cierres, 20, 0.85, (.., 20)) sobre las ultimas L velas + el dia de hoy */
  extern double sqrt(double);
  static double z[8000][20]; static int ok[8000];
  for(int t=19;t<T;t++){double m=0,v=0;ok[t]=1;for(int k=0;k<20;k++){double y=x[t-19+k];if(!(y>0))ok[t]=0;m+=y;}m/=20;
    for(int k=0;k<20;k++){double d=x[t-19+k]-m;v+=d*d;}v=sqrt(v/20);if(!(v>0))ok[t]=0;if(ok[t])for(int k=0;k<20;k++)z[t][k]=(x[t-19+k]-m)/v;}
  for(int t=0;t<T;t++){casos[t]=0;s10[t]=p10[t]=s20[t]=p20[t]=0;int s=t-L;if(s<0||!ok[t]||!(x[s]>0))continue;int ult=-1000000,n=0;
    for(int e=s+19;e<=t-41;e++){if(!ok[e]||e-ult<10)continue;double c=0;for(int k=0;k<20;k++)c+=z[t][k]*z[e][k];
      if(c/20>=0.85){ult=e;n++;double a=x[e+10]/x[e]-1,b=x[e+20]/x[e]-1;p10[t]+=a;p20[t]+=b;s10[t]+=a>0;s20[t]+=b>0;}}
    casos[t]=n;if(n){s10[t]/=n;s20[t]/=n;p10[t]*=100.0/n;p20[t]*=100.0/n;}}}
"""


def parecidos(C, L=270):
    d = tempfile.mkdtemp(); open(d + "/p.c", "w").write(_C)
    subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fno-finite-math-only", "-shared", "-fPIC", d + "/p.c", "-o", d + "/p.so", "-lm"], check=True)
    f = ctypes.CDLL(d + "/p.so").parecidos
    T, n = C.shape
    out = [np.zeros((T, n)) for _ in range(5)]
    for j in range(n):
        x = np.ascontiguousarray(np.nan_to_num(C[:, j])); ca = np.zeros(T, np.int32); r = [np.zeros(T) for _ in range(4)]
        P = lambda a, t=ctypes.c_double: a.ctypes.data_as(ctypes.POINTER(t))
        f(P(x), T, L, P(ca, ctypes.c_int), *[P(a) for a in r])
        for o, a in zip(out, [ca, *r]): o[:, j] = a
    return out


# ---------- reglas ----------
def reglas_comunes(P):
    from mesa.nucleo import calc
    H, L, C = P["H"], P["L"], P["C"]
    with np.errstate(all="ignore"):
        m20, m50 = rol(C, 20, "mean"), rol(C, 50, "mean")
        mx, mn = atras(rol(H, 20, "max"), 1), atras(rol(L, 20, "min"), 1)
        quiebre = (C > mx) & (m20 > m50)
        d = np.diff(C, axis=0, prepend=np.nan * C[:1])
        su, ba = rol(np.maximum(d, 0), 14, "mean"), rol(np.maximum(-d, 0), 14, "mean")
        rsi = np.where(ba == 0, 100.0, 100 - 100 / (1 + su / ba))
        cand = (rsi <= 32) & ~quiebre & ~(C < mn)
    sop = np.zeros_like(cand)
    for i, j in zip(*np.nonzero(cand)):
        if i < 130: continue
        v = [{"minimo": x} for x in L[i - 120:i, j]]
        s = calc.soporte_cercano(v, C[i, j]) if np.isfinite(L[i - 120:i, j]).all() else None
        sop[i, j] = bool(s and C[i, j] <= s["nivel"] * 1.03)
    n, s10, p10, s20, p20 = parecidos(C)
    return {"tecnico_quiebre": (quiebre, 10), "tecnico_soporte": (sop, 10), "historiador": ((n >= 8) & (s10 >= 0.60) & (p10 > 0), 10),
            "historia_acompana": ((n >= 8) & (s20 >= 0.65) & (p20 >= 3), 40)}


def reglas_cazador(P):
    O, H, L, C, V = (P[k] for k in "OHLCV")
    with np.errstate(all="ignore"):
        m50, m150, m200 = (rol(C, n, "mean") for n in (50, 150, 200))
        mx, mn, v20 = rol(C, 252, "max"), rol(C, 252, "min"), atras(rol(V, 20, "mean"), 1)
        rs = pd.DataFrame(C / atras(C, 126) - 1).rank(axis=1, pct=True).to_numpy()
        r10, r50 = rol(C, 10, "max") / rol(C, 10, "min") - 1, rol(C, 50, "max") / rol(C, 50, "min") - 1
        return {"cazador_tendencia": ((C > m50) & (m50 > m150) & (m150 > m200) & (m200 > atras(m200, 20)) & (C >= .75 * mx) & (C >= 1.3 * mn) & (rs >= .7), 20),
                "cazador_maximo52": ((C >= atras(mx, 1)) & (V >= 1.5 * v20) & (v20 > 0), 20), "cazador_gap": (PP.s_gap(P), 20),
                "cazador_contraccion": ((r50 > 0) & (r10 / r50 < .35) & (C >= .9 * mx) & (C > m50), 20)}


def regla_wallstreet(P, spy, vix, tnx):
    C = P["C"]
    with np.errstate(all="ignore"):
        clima = np.where(spy > pd.Series(spy).rolling(200).mean().to_numpy(), .5, -.5) + np.where(vix >= 30, -.3, np.where(vix <= 16, .2, 0))
        clima = clima - np.where(tnx - np.r_[np.full(20, np.nan), tnx[:-20]] >= .25, .2, 0)
        mom = atras(C, 21) / atras(C, 252) - 1
        p70 = np.nanquantile(np.where(np.isfinite(mom).any(1)[:, None], mom, 0), .7, axis=1)[:, None]
        return (C > rol(C, 200, "mean")) & (mom >= p70) & (clima > -.4)[:, None]


def anticipador_arg(acc, merv, rp, ccl, fechas, tks, h=20, meta=.12, propio=False):
    """El mismo modelo de la mesa (mismos rasgos y ajuste), reentrenado una vez por año SOLO con lo anterior. Umbral: 10% más alto de lo aprendido."""
    from mesa.agentes import anticipo as A
    m, r, c = (dict(sorted(x.items())) for x in (merv, rp, ccl))
    pos, cx = {f: i for i, f in enumerate(fechas)}, {}
    D, J, X, Y = [], [], [], []
    for j, t in enumerate(tks):
        f = acc[t]
        for i in range(80, len(f)):
            fe = f[i]["fecha"]
            if fe not in pos: continue
            if fe not in cx: cx[fe] = A.contexto_mkt(fe, m, r, c)
            D.append(pos[fe]); J.append(j); X.append(A.rasgos(f[i - 80:i + 1], 80, cx[fe]))
            fu = [y["c"] for y in f[i + 1:i + 1 + h]]
            Y.append(np.nan if len(fu) < h else float(max(fu) / (f[i + 1].get("o") or fu[0]) - 1 >= meta))
    D, J, X, Y = np.array(D), np.array(J), np.array(X, float), np.array(Y)
    S = np.zeros((len(fechas), len(tks)), bool)
    for ini in range(750, len(fechas), 250):
        a = (D < ini - h - 1) & np.isfinite(Y); b = (D >= ini) & (D < ini + 250)
        if a.sum() < 2000 or not b.any(): continue
        mu, sd = X[a].mean(0), X[a].std(0) + 1e-9
        def arma(q):
            z = np.clip((X[q] - mu) / sd, -6, 6); return np.hstack([np.ones((len(z), 1)), z, z ** 2])
        Xa, ya = arma(a), Y[a]; w = np.zeros(Xa.shape[1])
        for _ in range(500):
            p = 1 / (1 + np.exp(np.clip(-Xa @ w, -50, 50))); w -= .5 * (Xa.T @ (p - ya) / len(ya) + np.r_[0, w[1:]] / len(ya))
        s = arma(b) @ w; k = s >= np.quantile(s if propio else Xa @ w, .9)
        S[D[b][k], J[b][k]] = True
    return S


# ---------- medición ----------
def futuro(P, h, entrada, monto):
    antes = dict(PP.OPC); PP.OPC.update(entrada=entrada, monto=monto)
    F = PP.futuro(P, h); PP.OPC.update(antes)
    return F


def diaria(P, d, j, h, entrada, costo, a, b):
    """Retorno diario de la cartera entre las ruedas a y b (b no incluida)."""
    C = P["C"]; T = len(C); suma, n = np.zeros(T), np.zeros(T)
    with np.errstate(all="ignore"):
        R = np.clip(np.nan_to_num(C / atras(C, 1) - 1), -.6, .6)
    for x, y in zip(d, j):
        e, s = x + 1, x + h
        r = R[e:s + 1, y].copy()
        r[0] = np.clip(C[e, y] / P["O"][e, y] - 1, -.6, .6) if entrada == "O" else 0.0
        r[0] -= costo / 200; r[-1] -= costo / 200
        suma[e:s + 1] += r; n[e:s + 1] += 1
    return (suma / np.maximum(n, TOPE))[a:b], n[a:b]


def sharpe(r):
    return float(r.mean() / r.std() * math.sqrt(252)) if len(r) > 60 and r.std() > 0 else None


def medir(nombre, P, S, h, fechas, entrada, monto, lo):
    T = len(fechas); corte = lo + int((T - lo) * .7)
    F = futuro(P, h, entrada, monto); S = S.copy(); S[:lo] = False
    d, j = unicas(S, F, h)
    with np.errstate(all="ignore"):
        grupo = np.nanmean(F, axis=1)
    A, B = d + h < corte, d >= corte
    r2 = lambda v: None if v is None else round(float(v), 2)
    out = {"regla": nombre, "plazo": h, "compras": [int(A.sum()), int(B.sum())]}
    if A.sum() < 20 or B.sum() < 20:
        return {**out, "sin": "menos de 20 compras en un tramo"}
    an = (corte - lo) / 252
    ra, na = diaria(P, d[A], j[A], h, entrada, COSTO, lo, corte); rb, nb = diaria(P, d[B], j[B], h, entrada, COSTO, corte, T)
    sa, sb = sharpe(ra), sharpe(rb)
    raya = math.sqrt(2 * math.log(N_PRUEBAS) / an)
    g, x = F[d, j] - COSTO, F[d, j] - COSTO - grupo[d]
    meses = defaultdict(list)
    for k in np.flatnonzero(B): meses[fechas[d[k]][:7]].append((g[k], x[k]))
    ms = [np.array(v) for v in meses.values()]; R = np.random.default_rng(20261226)
    bo = np.array([np.concatenate([ms[i] for i in R.integers(0, len(ms), len(ms))]).mean(0) for _ in range(2000)])
    q = np.percentile(bo, [5, 95], axis=0)
    def mant(a, b):  # mantener todo el grupo en partes iguales
        with np.errstate(all="ignore"):
            r = P["C"][a:b] / P["C"][a - 1:b - 1] - 1
        r[~np.isfinite(F[a:b])] = np.nan  # solo papeles que se podían operar
        z = np.nan_to_num(np.nanmean(np.clip(r, -.6, .6), axis=1)) if np.isfinite(r).any() else np.zeros(b - a)
        return sharpe(z[: len(z) - h])
    gm = np.nanmean(grupo[lo:corte - h]), np.nanmean(grupo[corte:])
    ctl = {"1_suerte": sa is not None and sa > raya, "2_final": g[B].mean() > 0 and (sb or 0) > 0, "3_costo_doble": g[B].mean() - COSTO > 0, "4_mantener": x[B].mean() > 0}
    return {**out, "desde": fechas[lo], "corte": fechas[corte], "hasta": fechas[-1], "sharpe_primero": r2(sa), "raya_suerte": r2(raya),
            "aguanta": None if not sa or sa <= 0 else (">1e6" if sa * sa * an / 2 > 13.8 else round(math.exp(sa * sa * an / 2))), "sharpe_final": r2(sb),
            "neto_primero": r2(g[A].mean()), "neto_final": r2(g[B].mean()), "mediana_final": r2(np.median(g[B])), "neto_final_rango90": [r2(q[0][0]), r2(q[1][0])],
            "costo_doble_final": r2(g[B].mean() - COSTO), "contra_grupo_primero": r2(x[A].mean()), "contra_grupo_final": r2(x[B].mean()),
            "contra_grupo_rango90": [r2(q[0][1]), r2(q[1][1])], "momento": [r2(grupo[d[A]].mean() - gm[0]), r2(grupo[d[B]].mean() - gm[1])], "meses_final": len(ms), "mantener_sharpe": [r2(mant(lo, corte)), r2(mant(corte, T))],
            "invertido_final_pct": round(100 * float(np.minimum(nb / TOPE, 1).mean())), "controles": {k: bool(v) for k, v in ctl.items()}, "pasa": int(sum(ctl.values()))}


def testigos(P, n):
    R = np.random.default_rng(7); F = futuro(P, 20, "C", 0)
    with np.errstate(all="ignore"):
        tr = (F > 5) & (R.random(F.shape) < .05)
    return {"testigo_azar": (R.random(F.shape) < .01, 20), "testigo_tramposa": (tr, 20)}


def correr(cual):
    from mesa.datos import gratis
    lo = {}
    if cual == "arg":
        from mesa.agentes import anticipadores as AA
        acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10)
        cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
        fechas = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fechas); entrada, monto = "C", 1e5
        reg = {"rebote": (PP.s_rebote(P), 63), "retroceso": (PP.s_retroceso(P), 63), "panico": (PP.s_panico(P), 63),
               "anticipador_arg": (anticipador_arg(acc, merv, rp, ccl, fechas, tks), 20)}
        lo["anticipador_arg"] = 750
    else:
        ser = PP.bajar(PP.universo("cedears")); spy = gratis.yahoo_ohlcv("SPY", "10y"); fechas = [x["fecha"] for x in spy]
        P, tks = PP.panel(ser, fechas); entrada, monto = "O", 0.0
        se = lambda s: pd.Series(dict(gratis.yahoo(s, "10y")), dtype=float).reindex(fechas).ffill().to_numpy()
        reg = {**reglas_cazador(P), "wallstreet": (regla_wallstreet(P, se("SPY"), se("^VIX"), se("^TNX")), 60), "panico_gana": (panico_gana(P, tks, fechas), 63)}
    reg.update(reglas_comunes(P)); reg.update(testigos(P, 0))
    print("@@", json.dumps({"grupo": cual, "papeles": len(tks), "ruedas": len(fechas), "desde": fechas[0], "hasta": fechas[-1]}), flush=True)
    for k, (S, h) in reg.items():
        print("@@", cual, json.dumps(medir(k, P, S, h, fechas, entrada, monto, lo.get(k, INI)), ensure_ascii=False), flush=True)
    if cual == "arg":
        a, b = reg["anticipador_arg"][0], anticipador_arg(acc, merv, rp, ccl, fechas, tks, propio=True)
        extra = [("anticipador_arg apertura", a, 20, "O", 1e5), ("anticipador_arg sin filtro", a, 20, "C", 0), ("anticipador_arg 10% del año", b, 20, "C", 1e5),
                 ("anticipador_arg 10% del año apertura sin filtro", b, 20, "O", 0)]
    else:
        extra = [(k + " a 60", reg[k][0], 60, "O", 0) for k in reg if k.startswith("cazador")]
    for k, S, h, en, mo in extra:
        print("@@ DESPUES", cual, json.dumps(medir(k, P, S, h, fechas, en, mo, 750 if cual == "arg" else INI), ensure_ascii=False), flush=True)


def panico_gana(P, tks, fechas):
    from concurrent.futures import ThreadPoolExecutor
    from mesa.agentes import fundamentos as FU, ganancia12m as G
    S = PP.s_panico(P); d, j = unicas(S, futuro(P, 63, "O", 0), 20); cik = FU._ciks()
    def baja(t):
        time.sleep(.35)
        try: return t, FU.hechos(cik[t])["facts"].get("us-gaap", {})
        except Exception: return t, None
    with ThreadPoolExecutor(3) as ex:
        sg = dict(ex.map(baja, [tks[c] for c in sorted(set(j)) if tks[c] in cik]))
    print("SEC: con balance", sum(1 for v in sg.values() if v), "de", len(set(j)))
    out = np.zeros_like(S)
    for a, b in zip(d, j):
        g = sg.get(tks[b]); e = G.calcular(g, fechas[a]) if g else None
        out[a, b] = bool(e and e["eps"] > 0)
    return out


if __name__ == "__main__":
    t0 = time.time(); correr(sys.argv[1]); print("segundos", round(time.time() - t0))
