"""31/12/2026 (Clau): ¿"no perseguir" ayuda o hace perder las ganadoras? Repite, con más rigor, scripts/probar_no_perseguir.py (19/11).
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Regla de hoy (mesa/agentes/riesgo.py): si el papel sube 2,5% o más en el día, el límite de compra va 0,5 ATR (14 ruedas) más abajo.
Definido ANTES de mirar resultados; no se ajusta.
Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002. Argentinas (dólares CCL, US$ 100.000 por día) solo informan.
Señal al cierre de un día con suba de 2,5% o más; un caso por papel cada 20 ruedas.
  TENDENCIA = papel arriba de su media de 200 (principal). GAP = gap con volumen, la regla del Cazador. TODAS = cualquier papel.
AHORA = compra en la apertura siguiente (argentinas: cierre siguiente).
LIMITE = orden a cierre - 0,5 ATR, vigente 5 ruedas (lo que espera la simulación de la mesa). Si abre más abajo, paga la apertura.
  Si no entra, no hay compra: esa señal da 0 (EFECTIVO) o la plata va al promedio del grupo, con comisión (GRUPO).
Las dos se siguen hasta 60 ruedas después de la señal con las alarmas de HOY (tope 8%; desde +5% la mitad de lo ganado; desde +12%, 20% debajo
del máximo y nunca debajo de la compra). Se decide al cierre y se vende en la apertura siguiente. Comisión 1,2% ida y vuelta.
Medida: AHORA menos LIMITE, POR SEÑAL (cuentan las que no entran). Rango 95% sorteando semestres enteros.
VARA: SACAR la regla = en TENDENCIA, en los DOS exámenes, rango de GRUPO entero sobre cero y EFECTIVO positivo.
      DEJARLA CON PRUEBA = lo mismo al revés (rango de GRUPO entero bajo cero y EFECTIVO negativo, en los dos).
      Cualquier otra cosa = no hay diferencia probada.
      (Corregido con mercados inventados, antes de la corrida real: mandaba EFECTIVO, y sin ningún efecto real daba a favor de comprar ya en 7 de
      12 mercados, solo por estar más tiempo invertido en un mercado que sube. GRUPO saca ese premio.
      Con la vara nueva, sin efecto: 7 a favor de comprar ya y 3 del límite en 60 mercados, por examen; por eso se piden los dos.)
Informan: orden de 1 rueda; límite al cierre y a 0,25 ATR; mantener 60 ruedas sin alarmas; esperar 5 ruedas y si no entró comprar igual; límite
exigente (el precio tiene que pasarlo 0,2%); suba de 2,5-5% y de 5% o más; las mismas órdenes en días tranquilos (de 0 a 2,5%); por mitades.
Límites: solo papeles que hoy existen; la mesa mira la suba durante la rueda y acá se mira al cierre; sin soporte, votos ni noticias."""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, HP, r2 = 1.2, 60, A.r2
dice = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def seguir(P, I, d, j, f, px, desde_apertura):
    """Compra en la rueda f al precio px; alarmas de HOY hasta d+HP. Devuelve (efectivo, grupo, sin alarmas) en %, por compra."""
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; n = len(d); ef, gr, sa = (np.full(n, np.nan) for _ in range(3))
    for i in range(n):
        t0, t1, k, b = f[i], d[i] + HP, j[i], px[i]; c = C[t0:t1 + 1, k]
        h = H[t0:t1 + 1, k].copy(); h[0] = h[0] if desde_apertura else c[0]  # el máximo de ese día pudo ser antes de comprar
        m = np.maximum(np.maximum.accumulate(h), b); v = np.where(m >= b * 1.05, b + (m - b) / 2, b * .92)
        si = np.concatenate([[False], np.logical_or.accumulate(c >= b * 1.12)[:-1]]); v = np.where(si, np.maximum(np.maximum.accumulate(np.where(si, 0, np.maximum(v, 0))).clip(b), m * .8), v)
        s = np.flatnonzero(c[:-1] <= v[:-1]); fin = c[-1] / b
        if len(s): e = t0 + s[0] + 1; p = en[e, k] / b; ef[i] = p; gr[i] = p * (1 - COSTO / 100) * I[t1] / I[e]
        else: ef[i] = gr[i] = fin
        sa[i] = fin
    return (ef - 1) * 100 - COSTO, (gr - 1) * 100 - COSTO, (sa - 1) * 100 - COSTO


def limite(P, d, j, nivel, dias, colchon=0.):
    """(entró, rueda, precio) de una orden límite puesta después del cierre d."""
    O, L, V = P["O"], P["L"], P["V"]; ent = np.zeros(len(d), bool); f = d + 1; px = np.full(len(d), np.nan); cierre = PP.OPC["entrada"] == "C"
    for h in range(1, dias + 1):
        t = d + h; abre = (O[t, j] <= nivel) & (not cierre)  # argentinas: la apertura de Yahoo no es confiable
        x = ~ent & (V[t, j] > 0) & (abre | (L[t, j] <= nivel * (1 - colchon))); px[x] = np.where(abre[x], O[t[x], j[x]], nivel[x]); f = np.where(x, t, f); ent |= x
    return ent, f, px


def comparar(P, I, d, j, sem, R, atr, dist=.5, dias=5, colchon=0., corto=False):
    C, en = P["C"], P[PP.OPC["entrada"]]; s = sem[d]; aO = PP.OPC["entrada"] == "O"
    a = seguir(P, I, d, j, d + 1, en[d + 1, j], aO); ent, f, px = limite(P, d, j, C[d, j] - dist * atr[d, j], dias, colchon)
    l = [np.zeros(len(d)), (I[d + HP] / I[d + dias] - 1) * 100 - COSTO, np.zeros(len(d))]
    if ent.any():
        for q, x in zip(l, seguir(P, I, d[ent], j[ent], f[ent], px[ent], False)): q[ent] = x
    r = {"n": len(d), "entra_pct": r2(ent.mean() * 100), "ahora": r2(a[0].mean()), "limite": r2(l[0].mean())}
    for k, nom in enumerate(("EFECTIVO", "GRUPO", "sin_alarmas")): x = a[k] - l[k]; r[nom] = [r2(x.mean()), rango(x, s, R)]
    if corto: return r
    g = lambda x: r2(x.mean()) if len(x) else None; big = a[2] >= 20
    r |= {"papeles": len(set(j)), "limite_cuando_entra": g(l[0][ent]), "ahora_en_esas": g(a[0][ent]), "ahora_en_las_que_no_entran": g(a[0][~ent]), "descuento_medio_pct": g((1 - px[ent] / en[d + 1, j][ent]) * 100),
          "ganan_ahora_pct": r2((a[0] > 0).mean() * 100), "ganan_limite_cuando_entra_pct": g((l[0][ent] > 0) * 100.), "peor5": [r2(np.percentile(a[0], 5)), r2(np.percentile(l[0], 5))],
          "grandes_ganadoras_20pct": {"casos": int(big.sum()), "el_limite_se_pierde_pct": g((~ent[big]) * 100.), "se_pierde_del_resto_pct": g((~ent[~big]) * 100.)}}
    # esperar 5 ruedas y, si no entró, comprar igual en la rueda siguiente
    e = l[0].copy(); no = np.flatnonzero(~ent)
    if len(no): e[no] = seguir(P, I, d[no], j[no], d[no] + dias + 1, en[d[no] + dias + 1, j[no]], aO)[0]
    r["AHORA_menos_esperar_y_comprar_igual"] = [r2((a[0] - e).mean()), rango(a[0] - e, s, R)]
    x = a[0] - l[0]; md = np.median(s); r["por_mitades"] = [g(x[s <= md]), g(x[s > md])]
    return r


def medir(nom, P, fe, desde="0"):
    C, H, L = P["C"], P["H"], P["L"]; T = len(C); R = np.random.default_rng(20261231); a = max(261, int(np.searchsorted(fe, desde)))
    with np.errstate(all="ignore"):
        v = C / atras(C, 1) - 1; I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(v, -.6, .6), axis=1))).cumsum())
        pc = atras(C, 1); atr = rol(np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))), 14, "mean"); ten = C > rol(C, 200, "mean")
    F = np.where(np.isfinite(atr), PP.futuro(P, 20), np.nan); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); out = {}
    def casos(S):
        S = S.copy(); S[:a] = False; S[T - HP - 2:] = False; return PP.unicas(S, F)
    fuerte = v >= .025
    for tipo, S in (("TENDENCIA", fuerte & ten), ("GAP", PP.s_gap(P) & fuerte), ("TODAS", fuerte)):
        d, j = casos(S)
        if len(d) < 40: dice(nom, tipo, {"pocos": len(d)}); continue
        out[tipo] = r = comparar(P, I, d, j, sem, R, atr); r["desde"], r["hasta"] = fe[d.min()], fe[d.max()]; dice(nom, tipo, r)
        if tipo == "TODAS": continue
        for q, kw in (("orden_1_rueda", {"dias": 1}), ("limite_al_cierre", {"dist": 0.}), ("limite_0,25_ATR", {"dist": .25}), ("limite_exigente", {"colchon": .002})): dice(nom, tipo, q, comparar(P, I, d, j, sem, R, atr, corto=True, **kw))
    for q, S in (("suba_2,5_a_5", fuerte & (v < .05) & ten), ("suba_5_o_mas", (v >= .05) & ten), ("dia_tranquilo_0_a_2,5", (v >= 0) & ~fuerte & ten)):
        d, j = casos(S); dice(nom, "TENDENCIA", q, comparar(P, I, d, j, sem, R, atr, corto=True) if len(d) >= 40 else {"pocos": len(d)})
    return out.get("TENDENCIA", {})


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("CEDEARS", P, spy, "2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    P, _ = PP.panel(lim(A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")), spy); y = medir("SP500", P, spy)
    g, e = [z["GRUPO"] for z in (x, y)], [z["EFECTIVO"][0] for z in (x, y)]
    dice("VARA", {"SACAR": all(q[1][0] > 0 for q in g) and min(e) > 0, "DEJARLA_CON_PRUEBA": all(q[1][1] < 0 for q in g) and max(e) < 0})
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
