"""27/12/2026 (pedido de Clau, a partir de cuatro láminas de un tweet): ¿un clímax de volumen avisa cuándo vender una ganadora?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados:
  Ganadora estirada: subió 25% o más en 63 ruedas y ese día toca el máximo de 60 ruedas.
  TECHO = estirada + volumen de 2 veces o más el promedio de las 20 ruedas anteriores y el más alto de 60 + recorrido del día de 1,5 veces
    o más el normal (ATR 20 previo) + cierre en la mitad de abajo del recorrido (rechazo).
  TECHO CONFIRMADO = en las 3 ruedas siguientes, un cierre por debajo del mínimo del día del clímax (la señal es ese día).
  Para entender: techo_sin_rechazo (sin mirar el cierre), techo_3x (volumen de 3 veces), estirada_sin_volumen (rechazo y recorrido, con volumen
    menor a 1,5 veces: si da igual que TECHO, el volumen no aporta).
  PISO (espejo, para comprar) = bajó 25% o más en 63 ruedas, mínimo de 60, mismo volumen y recorrido, cierre en la mitad de arriba.
  Venta o compra al día siguiente: CEDEARs a la apertura (EE.UU., dólares); ARG al cierre (dólares CCL, US$ 100.000 o más por día).
  Plazo principal 20 ruedas; se muestran 5, 10 y 60. Un caso por papel cada 20 ruedas. Principales: TECHO y TECHO CONFIRMADO, a 20, por grupo.
Medidas (F = lo que hizo el papel DESPUÉS de la señal):
  F: si es negativo, vender sirvió; si es positivo, se regaló esa suba.
  contra_parecidas: F menos lo que hicieron desde ese mismo día otras igual de estiradas (o caídas, en PISO), de volatilidad parecida y sin
    clímax. Es la vara: vender por el clímax tiene que ser mejor que vender cualquier otra ganadora. Rango 95% sorteando meses enteros.
  contra_grupo: F menos el promedio de todo el grupo el mismo día.
Para darla por buena (techo): contra_parecidas < 0 con el rango 95% entero bajo cero, y negativa en el 70% inicial y en el 30% final.
Testigos: "azar" (estiradas sorteadas) no tiene que pasar; "tramposa" (mira el futuro) sí.
Corregido con datos inventados, ANTES de la primera corrida real: la comparación iba a usar 5 ruedas antes o después, y eso sesgaba +0,6 a +0,9.
Límites: solo papeles que hoy existen; no separa balances ni noticias; el volumen de Buenos Aires es el de Yahoo.
"""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

COSTO, INI = 1.2, 90


def piezas(P):
    O, H, L, C, V = (P[k] for k in "OHLCV")
    pc = atras(C, 1)
    tr = np.fmax(H, pc) - np.fmin(L, pc)
    with np.errstate(all="ignore"):
        return {"r63": C / atras(C, 63) - 1, "max60": H >= rol(H, 60, "max"), "min60": L <= rol(L, 60, "min"),
                "vr": V / atras(rol(V, 20, "mean"), 1), "vmax": V >= rol(V, 60, "max"), "ancho": tr / atras(rol(tr, 20, "mean"), 1),
                "lugar": np.where(H > L, (C - L) / np.where(H > L, H - L, 1), 0.5), "vol": rol(np.log(C / pc), 60, "std")}


def confirmada(S, P, n=3):
    C, L = P["C"], P["L"]; out = np.zeros_like(S)
    for i, j in zip(*np.nonzero(S)):
        for k in range(i + 1, min(i + 1 + n, len(C))):
            if C[k, j] < L[i, j]:
                out[k, j] = True; break
    return out


def senales(P):
    z = piezas(P)
    est, cai = (z["r63"] >= .25) & z["max60"], (z["r63"] <= -.25) & z["min60"]
    vol2, ancho = (z["vr"] >= 2) & z["vmax"], z["ancho"] >= 1.5
    techo = est & vol2 & ancho & (z["lugar"] <= .5)
    s = {"TECHO": techo, "TECHO_CONFIRMADO": confirmada(techo, P), "techo_sin_rechazo": est & vol2 & ancho, "techo_3x": techo & (z["vr"] >= 3),
         "estirada_sin_volumen": est & (z["vr"] < 1.5) & ancho & (z["lugar"] <= .5), "PISO": cai & vol2 & ancho & (z["lugar"] >= .5)}
    clima = pd.DataFrame(((z["vr"] >= 2) & z["vmax"]).astype(float)).rolling(20, min_periods=1).max().to_numpy() > 0
    # parecidas: siguen estiradas (o caídas) sin exigir el máximo del día, sin volumen de clímax en las últimas 20 ruedas
    ref = {"alza": (z["r63"] >= .25) & ~clima, "baja": (z["r63"] <= -.25) & ~clima}
    for a in list(s.values()) + list(ref.values()): a[:INI] = False
    return s, ref, z["vol"]


def parecidas(d, j, F, M, vol):
    out = np.full(len(d), np.nan)
    for n, (a, b) in enumerate(zip(d, j)):
        lo, hi = a, a + 1
        f = F[lo:hi]
        with np.errstate(all="ignore"):
            q = vol[lo:hi] / vol[a, b]
            m = M[lo:hi] & np.isfinite(f) & (q > .67) & (q < 1.5)
        m[:, b] = False
        por = [f[m[:, k], k].mean() for k in np.flatnonzero(m.any(0))]  # un voto por papel
        if len(por) >= 3: out[n] = np.mean(por)
    return out


def rango(x, meses, R, n=4000):
    u, inv = np.unique(meses, return_inverse=True)
    s, c = np.bincount(inv, x), np.bincount(inv)
    k = R.integers(0, len(u), (n, len(u)))
    return [round(float(v), 2) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def medir(nom, S, M, P, vol, fechas, h, ps):
    F = PP.futuro(P, h); d, j = unicas(S, F, 20)
    out = {"senal": nom, "plazo": h, "casos": len(d)}
    if len(d) < 15: return {**out, "sin": "menos de 15 casos"}
    r2 = lambda v: round(float(v), 2)
    f = F[d, j]; g = f - np.nanmean(F, axis=1)[d]; x = f - parecidas(d, j, F, M, vol); ok = np.isfinite(x)
    mes = np.array([fechas[i][:7] for i in d]); corte = INI + int((len(fechas) - INI) * .7); R = np.random.default_rng(20261227)
    C, H, L = P["C"], P["H"], P["L"]
    en = P[PP.OPC["entrada"]][d + 1, j]
    out.update(papeles=len(set(j)), meses=len(set(mes)), F=r2(f.mean()), F_mediana=r2(np.median(f)), F_rango95=rango(f, mes, R), baja_pct=r2((f < 0).mean() * 100),
               cae_10_pct=r2((f <= -10).mean() * 100), sube_10_pct=r2((f >= 10).mean() * 100),
               mejor_momento_mediana=r2(np.median([H[a + 1:a + h + 1, b].max() / e * 100 - 100 for a, b, e in zip(d, j, en)])),
               peor_momento_mediana=r2(np.median([L[a + 1:a + h + 1, b].min() / e * 100 - 100 for a, b, e in zip(d, j, en)])),
               contra_grupo=r2(g.mean()), contra_grupo_rango95=rango(g, mes, R))
    if ok.sum() >= 15:
        y, a, b = x[ok], d[ok] < corte - h, d[ok] >= corte
        t = [r2(y[q].mean()) if q.sum() >= 5 else None for q in (a, b)]; rg = rango(y, mes[ok], R); s = -1 if ps == "alza" else 1
        out.update(con_parecidas=int(ok.sum()), contra_parecidas=r2(y.mean()), contra_parecidas_mediana=r2(np.median(y)), contra_parecidas_rango95=rg,
                   tramos=t, casos_tramos=[int(a.sum()), int(b.sum())],
                   pasa=bool(all(s * v > 0 for v in rg) and all(v is not None and s * v > 0 for v in t)))
    return out


def correr(cual, P=None, fechas=None):
    if P is None and cual == "arg":
        from mesa.agentes import anticipadores as AA
        acc = AA.datos_arg(PP.universo("acciones"), 10)[0]
        cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
        fechas = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fechas)
    elif P is None:
        from mesa.datos import gratis
        ser = PP.bajar(PP.universo("cedears")); fechas = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(ser, fechas)
    PP.OPC.update(entrada="C", monto=1e5) if cual == "arg" else PP.OPC.update(entrada="O", monto=0.0)
    s, ref, vol = senales(P); R = np.random.default_rng(7)
    F20 = PP.futuro(P, 20)
    with np.errstate(all="ignore"):
        s["testigo_azar"] = ref["alza"] & (R.random(vol.shape) < .02)
        s["testigo_tramposa"] = ref["alza"] & (F20 < 0) & (R.random(vol.shape) < .02)
    print("@@", json.dumps({"grupo": cual, "papeles": P["C"].shape[1], "ruedas": len(fechas), "desde": fechas[0], "hasta": fechas[-1]}), flush=True)
    for k, S in s.items():
        for h in ((20,) if k.startswith("testigo") else (20, 5, 10, 60)):
            q = "baja" if k == "PISO" else "alza"
            print("@@", cual, json.dumps(medir(k, S, ref[q], P, vol, fechas, h, q), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    t0 = time.time(); correr(sys.argv[1]); print("segundos", round(time.time() - t0))
