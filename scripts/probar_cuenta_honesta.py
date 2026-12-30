"""30/12/2026 (idea de una guía de un tweet, aprobada por Clau): ¿la mesa cuenta bien (1) lo que gana en papel y (2) cuánto acertó un analista?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, ArgentinaDatos): sin IOL, IA, base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados
1 SIMULADOR (mesa/nucleo/simulacion.py). Las mismas compras contadas de dos formas:
    mesa    = la orden límite se da si el precio la toca; la alarma vende justo en la alarma; el objetivo, justo en el objetivo.
    honesta = la límite se da si abre en el límite o abajo (paga la apertura) o si lo perfora 0,2%; si abre debajo de la alarma vende a la apertura;
              si abre arriba del objetivo, también vende a la apertura (esto juega a favor).
  Compras: cualquier papel líquido cada 10 ruedas (sin elegir). Dos planes de la mesa:
    corto = límite medio ATR abajo, 5 ruedas para darse, alarma a 1,75 ATR, objetivo 2,5 veces el riesgo, 10 ruedas.
    largo = a mercado, alarma -25%, objetivo +20%, 63 ruedas.
  Comisión 1,2%. Diferencia = honesta - mesa, en puntos por operación, con meses al azar (2.000 veces).
  VARA para proponer el cambio: en algún grupo y plan la diferencia es de 0,3 puntos o más con el rango del 90% sin el cero,
    o en tandas de 10 operaciones las que pasan de ganar a perder superan a las que hacen lo contrario en 5 de cada 100 o más (10 cerradas deciden si un
    analista puede ser titular). Se cuenta la diferencia porque, con datos inventados y sin sesgo, el signo ya cambia 6 de cada 100 veces por ruido.
2 ACIERTOS (comite.pesos_vivos: con 30 señales a 10 ruedas ya pesa entre x0,4 y x2; no mira de cuántos días son).
  Cada regla de compra de la mesa hace de analista que arranca de cero, una vez por mes. El día que junta 30 señales vencidas se mira su peso, de cuántas
    ventanas de 10 ruedas salieron, y cómo le fue en las 63 ruedas siguientes.
  Con MENOS de 4 ventanas (lo que pide el sello del ranking):
    error = distancia entre el acierto que muestra y el de después, contra suponer 50% (x1).
    valor = (peso - 1) x lo que ganó después contra su grupo. Si el peso sirve, da más que cero.
  VARA para pedir 4 ventanas antes de pesar: en los dos grupos el error es mayor que suponer 50% y el rango del 90% del valor no queda arriba de cero.
Límites: solo papeles que hoy existen; velas diarias; no usa los votos reales; argentinas de la parte 1 en pesos y las demás en dólares.
"""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP

COM, R = 1.2, np.random.default_rng(20261230)
r2 = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 2)
di = lambda *a: print("@@", *[json.dumps(x, ensure_ascii=False) if isinstance(x, dict) else x for x in a], flush=True)


# ---------- 1. simulador ----------
def aperturas(P, arg):
    """Apertura creíble o NaN (sin apertura creíble se cuenta igual que la mesa)."""
    O, H, L, C, V = (P[k] for k in "OHLCV"); O = O.copy(); ant = PP.atras(C, 1)
    with np.errstate(all="ignore"):
        g, dia = O / ant - 1, C / O - 1
        O[~(V > 0) | (O == C) | (O > H * 1.001) | (O < L * .999) | ((g <= -.2) & (dia >= .15)) | (arg & (g <= -.4) & (dia > -.05))] = np.nan
    return O


def salida(O, H, L, C, V, e, ent, stop, obj, n, honesta):
    """Precio de venta y motivo. El día de compra solo se mira el cierre, como la mesa."""
    if C[e] <= stop: return (C[e] if honesta else stop), "stop"
    for k in range(e + 1, e + n + 1):
        if not V[k] > 0: continue
        if honesta and O[k] <= stop: return O[k], "stop"
        if honesta and O[k] >= obj: return O[k], "objetivo"
        if L[k] <= stop: return stop, "stop"
        if H[k] >= obj: return obj, "objetivo"
    return C[e + n], "plazo"


def operar(o, t, plan, atr, honesta):
    O, H, L, C, V = o
    if plan == "largo":
        e, ent = t, C[t]; stop, obj, n = ent * .75, ent * 1.2, 63
    else:
        lim = C[t] - .5 * atr; stop, obj, n = lim - 1.75 * atr, lim + 2.5 * 1.75 * atr, 10; e = None
        for k in range(t + 1, t + 6):
            if not V[k] > 0: continue
            if honesta and O[k] <= lim: e, ent = k, O[k]; break
            if L[k] <= (lim * .998 if honesta else lim): e, ent = k, lim; break
        if e is None: return None
        if stop <= 0: return None
    x, m = salida(O, H, L, C, V, e, ent, stop, obj, n, honesta)
    return (x / ent - 1) * 100 - COM, m


def simulador(nom, P, monto, arg, fechas):
    H, L, C, V = (P[k] for k in "HLCV"); O = aperturas(P, arg); ant = PP.atras(C, 1)
    with np.errstate(all="ignore"):
        A = PP.rol(np.nanmax(np.stack([H - L, np.abs(H - ant), np.abs(L - ant)]), 0), 14, "mean")
        liq = (PP.rol((V > 0).astype(float), 20, "sum") >= 18) & (PP.rol(C * V, 20, "mean") >= monto)
    for plan, fin in (("corto", 17), ("largo", 65)):
        fil, solo, n = [], 0, 0
        for t in range(260, len(C) - fin, 10):
            for j in np.flatnonzero(liq[t] & np.isfinite(C[t]) & (A[t] > 0)):
                o = (O[:, j], H[:, j], L[:, j], C[:, j], V[:, j]); n += 1
                a, b = operar(o, t, plan, A[t, j], False), operar(o, t, plan, A[t, j], True)
                if a and not b: solo += 1
                if a and max(abs(a[0]), abs(b[0]) if b else 0) < 200: fil.append((t, a[0], b[0] if b else np.nan, a[1] == "stop", a[1] == "objetivo"))
        F = np.array(fil, float); ok = np.isfinite(F[:, 2]); mes = np.array([fechas[int(t)][:7] for t in F[:, 0]])
        um, im = np.unique(mes, return_inverse=True); k = len(um); s = lambda w: np.bincount(im, w, k)
        sa, na, sb, nb = s(F[:, 1]), s(np.ones(len(F))), s(np.where(ok, F[:, 2], 0)), s(ok * 1.)
        ix = R.integers(0, k, (2000, k)); bo = sb[ix].sum(1) / nb[ix].sum(1) - sa[ix].sum(1) / na[ix].sum(1); q = np.percentile(bo, [5, 95])
        dif = sb.sum() / nb.sum() - sa.sum() / na.sum()
        cam = tot = peor = 0
        for i in range(k):  # tandas de 10 del mismo mes
            z = np.flatnonzero(im == i)
            if len(z) < 30: continue
            for _ in range(60):
                w = R.choice(z, 10, replace=False); x, y = F[w, 1].sum(), np.nansum(F[w, 2]); tot += 1; cam += (x > 0) != (y > 0); peor += x > 0 >= y
        g = np.where(ok, F[:, 2] - F[:, 1], 0); st, ob = F[:, 3] > 0, F[:, 4] > 0
        di(nom, plan, {"compras": len(F), "meses": k, "neto_mesa": r2(F[:, 1].mean()), "neto_honesta": r2(np.nanmean(F[:, 2])), "dif": r2(dif), "rango90": [r2(q[0]), r2(q[1])],
           "ganan_mesa_%": r2((F[:, 1] > 0).mean() * 100), "ganan_honesta_%": r2((F[ok, 2] > 0).mean() * 100), "limite_que_no_se_daba_%": r2(solo / len(F) * 100),
           "neto_mesa_de_las_que_no_se_daban": r2(F[~ok, 1].mean()) if (~ok).any() else None, "terminan_en_alarma_%": r2(st.mean() * 100), "dif_en_alarmas": r2(g[st & ok].mean()),
           "alarmas_con_salto_%": r2((g[st & ok] < -.01).mean() * 100), "dif_en_objetivos": r2(g[ob & ok].mean()), "tandas10_cambia_signo_%": r2(cam / max(tot, 1) * 100), "tandas10_de_ganar_a_perder_%": r2(peor / max(tot, 1) * 100)})
        di("VARA1", nom, plan, bool((abs(dif) >= .3 and q[0] * q[1] > 0) or (2 * peor - cam) / max(tot, 1) >= .05))


# ---------- 2. aciertos ----------
def peso(hit):
    from mesa.agentes import comite
    return 0.0 if hit < .35 else comite._peso(hit)


def aciertos(nom, P, reglas):
    C = P["C"]; T = len(C); F = np.full_like(C, np.nan); F[:-10] = (C[10:] / C[:-10] - 1) * 100
    F[~(PP.rol((P["V"] > 0).astype(float), 20, "sum") >= 15) | (np.abs(F) > 80)] = np.nan
    with np.errstate(all="ignore"): G = np.nanmean(F, 1)
    fil = []
    for i, (k, S) in enumerate(reglas.items()):
        d, j = np.nonzero(S & np.isfinite(F)); r = F[d, j]; x = r - G[d]  # ya vienen ordenadas por día
        for s in range(260, T - 100, 21):
            a = np.searchsorted(d, s)
            if a + 30 > len(d): continue
            t = d[a + 29] + 10; b = np.searchsorted(d, t - 10, "right")  # todas las vencidas ese día
            u, v = np.searchsorted(d, [t + 1, t + 64])
            if t + 74 > T or v - u < 10: continue
            hit = (r[a:b] > 0).mean(); fut = (r[u:v] > 0).mean()
            fil.append((i, s, len(np.unique((d[a:b] - d[a]) // 10)), len(np.unique(d[a:b])), hit, fut, x[u:v].mean(), peso(hit), t))
    F2 = pd.DataFrame(fil, columns="regla s vent dias hit fut exc peso t".split()).drop_duplicates(["regla", "t", "hit"])
    out = {}
    for q, z in (("menos_de_4", F2[F2.vent < 4]), ("4_o_mas", F2[F2.vent >= 4])):
        if len(z) < 30: di(nom, q, {"casos": len(z), "sin": "pocos casos"}); continue
        z = z.assign(e=(z.hit - z.fut).abs() * 100, e5=(.5 - z.fut).abs() * 100, val=(z.peso - 1) * z.exc, b=z.s // 126)
        gs = [y[["e", "e5", "val"]].to_numpy() for _, y in z.groupby("b")]
        bo = np.array([np.concatenate([gs[i] for i in R.integers(0, len(gs), len(gs))]).mean(0) for _ in range(2000)])
        de, qv = np.percentile(bo[:, 0] - bo[:, 1], [5, 95]), np.percentile(bo[:, 2], [5, 95]); alto, bajo = z[z.peso >= 1.4], z[z.peso <= .7]
        out[q] = {"casos": len(z), "bloques_medio_año": len(gs), "dias_distintos_mediana": r2(z.dias.median()), "ventanas_mediana": r2(z.vent.median()), "error_de_lo_que_muestra": r2(z.e.mean()), "error_de_suponer_50": r2(z.e5.mean()),
                  "dif_error_rango90": [r2(de[0]), r2(de[1])], "valor_del_peso": r2(z.val.mean()), "valor_rango90": [r2(qv[0]), r2(qv[1])], "corr_acierto_antes_despues": r2(z.hit.corr(z.fut)),
                  "peso_alto": [len(alto), r2(alto.fut.mean() * 100), r2(alto.exc.mean())], "peso_bajo": [len(bajo), r2(bajo.fut.mean() * 100), r2(bajo.exc.mean())]}
        di(nom, q, out[q])
    m = out.get("menos_de_4"); di(nom, "arranques", len(F2), "con menos de 4 ventanas %", r2((F2.vent < 4).mean() * 100))
    di("VARA2", nom, bool(m and m["error_de_lo_que_muestra"] > m["error_de_suponer_50"] and not m["valor_rango90"][0] > 0))


def main():
    import probar_cuatro_controles as CC
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ua, uc = PP.universo("acciones"), PP.universo("cedears")
    ba = PP.bajar(ua, ".BA"); cu = pd.Series([x["fecha"] for f in ba.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(ba) * .4].index)
    P, tks = PP.panel(ba, fa); di("argentinas", "papeles", len(tks), "ruedas", len(fa), fa[0], fa[-1])
    ccl = AA.datos_arg(ua[:1], 10)[3]; tc = pd.Series(ccl).sort_index().reindex(fa).ffill().bfill().to_numpy(float)
    P1 = {**P, "V": P["V"] / tc[:, None]}  # solo para que el piso de liquidez quede en dólares
    simulador("argentinas", P1, 1e5, True, fa)
    ser = PP.bajar(uc); spy = gratis.yahoo_ohlcv("SPY", "10y"); fc = [x["fecha"] for x in spy]
    Q, tq = PP.panel(ser, fc); di("cedears", "papeles", len(tq), "ruedas", len(fc), fc[0], fc[-1])
    simulador("cedears", Q, 1e6, False, fc)
    aciertos("argentinas", P, {"rebote": PP.s_rebote(P), "retroceso": PP.s_retroceso(P), "panico": PP.s_panico(P), **{k: v[0] for k, v in CC.reglas_comunes(P).items()}})
    se = lambda s: pd.Series(dict(gratis.yahoo(s, "10y")), dtype=float).reindex(fc).ffill().to_numpy()
    aciertos("cedears", Q, {**{k: v[0] for k, v in CC.reglas_cazador(Q).items()}, "wallstreet": CC.regla_wallstreet(Q, se("SPY"), se("^VIX"), se("^TNX")),
                            "panico": PP.s_panico(Q), **{k: v[0] for k, v in CC.reglas_comunes(Q).items()}})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
