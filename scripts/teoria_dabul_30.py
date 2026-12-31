"""30/12/2026 (pedido de Clau: "13 CEDEARs más de diferentes rubros y varios años"). La Teoría Dabul v1, CONGELADA, papel por papel en 30 CEDEARs.
SOLO PRUEBA, fuentes públicas: sin IOL, sin IA, sin la base de la mesa ni la cartera. NO mezclar en main.

Definido ANTES de mirar. Los 13 se eligieron por rubro y por conocidos, sin mirar cómo les va con la teoría.
Solo años que el modelo no estudió: hasta 9/2002 y desde 4/2019. Aviso = 10% de CEDEARs con más chance ese día. Un aviso por papel cada 20 ruedas.
  Por papel: cuántas veces se cumplió la etapa con aviso, contra los demás CEDEARs el mismo día; y cuánto rindió a 60 ruedas contra el grupo (sin comisión).
  Los 13 nuevos juntos, los 17 de antes juntos y los 30 juntos: rango 99% por semestres. Esperado por los exámenes anteriores: +2,5 a +4 puntos de suba.
  ¿SE REPITE EN EL MISMO PAPEL? En todos los CEDEARs con 15 avisos o más en cada período: relación entre la ventaja de hasta 2002 y la de desde 2019.
     Si es cercana a cero, no sirve elegir "los papeles donde la teoría anda": lo que vale es el conjunto.
Límite: solo papeles que hoy existen.
"""
import json, os, sys, time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import teoria_dabul as TD
import teoria_dabul_historia as HI
from teoria_dabul import dice, r2

NUEVOS = {"JNJ": "Salud", "PG": "Consumo del hogar", "MCD": "Restaurantes", "NKE": "Indumentaria", "CAT": "Maquinaria", "BA": "Aviones", "T": "Telefonía", "V": "Pagos", "NEM": "Oro", "FCX": "Cobre", "DE": "Campo", "GM": "Autos", "ADBE": "Software"}


def main():
    from mesa.datos import gratis
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r)
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); todo = A.bajar(ced, "max"); corta = lambda s, a: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= a]) > 400}
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sp]; P, tks = PP.panel(corta(todo, "2002"), cal); N = len(tks); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True
    mod, _, casos = HI.entrenar(P, tks, cal, np.array([x["c"] for x in sp], float), esc); dice("ESCUELA", {"casos": casos, "debe_dar": 97407})
    gs = [x for x in gratis.yahoo_ohlcv("^GSPC", "max") if x["fecha"] >= "1968"]; cl = [x["fecha"] for x in gs]; P, tk = PP.panel(corta(todo, "1968"), cl); D = HI.armar(P, cl, np.array([x["c"] for x in gs], float)); fe = D["fe"]; C = P["C"]
    fuera = (fe < "2002-10") | (fe >= "2019-04"); ok = D["ok"] & fuera[:, None]; ok &= (ok.sum(1) >= 20)[:, None]; U = TD.contra_dia(D["F60"], ok); av, G, dj = {}, {}, {}; todos = HI.GALERIA + list(NUEVOS)
    for e in ("suba", "meseta"):
        av[e] = HI.puesto(D, mod, e, D["listo"] & (D["listo"].sum(1) >= 20)[:, None]) > .9; G[e] = TD.contra_dia(D["E"][e], ok); dj[e] = PP.unicas(av[e] & ok, D["F60"], 20)
    gal = {}
    for t in todos:
        if t not in tk: dice("PAPEL", {"falta": t}); continue
        w = tk.index(t); i0 = int(np.flatnonzero(np.isfinite(C[:, w]))[0]); tr = TD.tramos(C, D["E"], list(fe), w, fe[i0]); f = {"papel": t, "rubro": NUEVOS.get(t), "desde": fe[i0]}
        for e in ("suba", "baja", "meseta"): q = [(C[z, w] / C[a, w] - 1) * 100 for k, a, z in tr if k == e]; f[e] = [len(q), r2(np.median(q)) if q else None]
        for e in ("suba", "meseta"):
            d = dj[e][0][dj[e][1] == w]; f["aviso_" + e] = {"avisos": len(d), **({"cumplio_pct": r2(D["E"][e][d, w].mean() * 100), "los_demas_pct": r2((D["E"][e][d, w] - G[e][d, w]).mean() * 100), "contra_grupo_60": r2(U[d, w].mean())} if len(d) else {})}
        u = np.flatnonzero(D["listo"][:, w])[-1]; f["hoy"] = {"fecha": fe[u], "suba": bool(av["suba"][u, w]), "meseta": bool(av["meseta"][u, w])}; dice("PAPEL", f)
        gal[t] = {"fecha": list(fe[i0:]), "c": [r2(x) if x > 1 else round(float(x), 4) for x in C[i0:, w]], "tramos": [[k, str(fe[a]), str(fe[z])] for k, a, z in tr], "avisos": {"suba": [str(x) for x in fe[av["suba"][:, w] & fuera]]}}
    json.dump({t: v for t, v in gal.items() if t in NUEVOS}, open("scripts/resultados/teoria_dabul_galeria_13.json", "w"), ensure_ascii=False); R = np.random.default_rng(20261232)
    for nom, l in (("LOS_13_NUEVOS", list(NUEVOS)), ("LOS_17_DE_ANTES", HI.GALERIA), ("LOS_30", todos), ("TODOS_LOS_CEDEARS", tk)):
        for e in ("suba", "meseta"):
            d, j = dj[e]; m = np.isin(j, [tk.index(t) for t in l if t in tk]); d, j = d[m], j[m]; g, x, s = G[e][d, j] * 100, U[d, j], D["sem"][d]
            dice(nom, {"etapa": e, "avisos": len(d), "cumplio_pct": r2(D["E"][e][d, j].mean() * 100), "los_demas_pct": r2((D["E"][e][d, j] - G[e][d, j]).mean() * 100), "diferencia": [r2(g.mean()), TD.rango99(g, s, R)], "contra_grupo_60": [r2(x.mean()), TD.rango99(x, s, R)]})
    for e in ("suba", "meseta"):
        d, j = dj[e]; v = d < int(np.searchsorted(fe, "2002-10")); a, b, pa, pb = [], [], [], []
        for w in range(len(tk)):
            q, r = (j == w) & v, (j == w) & ~v
            if min(q.sum(), r.sum()) >= 15: a.append(G[e][d[q], w].mean()); b.append(G[e][d[r], w].mean()); pa.append(U[d[q], w].mean()); pb.append(U[d[r], w].mean())
        a, b, pa, pb = map(np.array, (a, b, pa, pb)); k = R.integers(0, len(a), (4000, len(a))); c = lambda x, y: [r2(np.corrcoef(x, y)[0, 1]), [r2(z) for z in np.percentile([np.corrcoef(x[i], y[i])[0, 1] for i in k], [.5, 99.5])]]
        arriba = a >= np.median(a); dice("SE_REPITE", {"etapa": e, "papeles": len(a), "relacion_acierto": c(a, b), "relacion_plata": c(pa, pb), "desde_2019_mejor_mitad_y_peor_mitad": [r2(b[arriba].mean() * 100), r2(b[~arriba].mean() * 100)]})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
