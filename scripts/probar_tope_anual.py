"""29/12/2026 (Clau: el tope de 5-8% es sobre toda la plata, por año). ¿Qué parte de la plata se puede tener invertida para respetarlo?
SOLO PRUEBA, fuentes públicas. NO mezclar en main. Definido ANTES de mirar. Sigue a probar_guia_tres.py (misma cartera simulada, 20 sorteos).
Año = 12 meses enteros sorteados (10.000), arrancando en 100. TOCA = en algún momento del año estuvo 8% (o 5%) debajo del arranque.
CIERRA = terminó el año 8% (o 5%) abajo. Parte = fracción del monto de hoy; el resto en efectivo a 0%. Carteras: reglas sin las que venían perdiendo,
y MANTENER = todo el grupo en partes iguales, sin elegir. Se busca la parte más grande con TOCA 8% en 5 de cada 100 años o menos, y en 10 o menos."""
import probar_guia_tres as G
from probar_guia_tres import *

PARTES = (1, .75, .6, .5, .4, .35, .3, .25, .2, .15, .1)


def anios(lg, me, R, n, g):
    u = [lg[me == m] for m in np.unique(me)]; u = [x for x in u if len(x) >= 15]; Z = np.zeros((len(u), max(map(len, u))))
    for i, x in enumerate(u): Z[i, :len(x)] = np.log1p(g * np.expm1(x))
    c = np.cumsum(Z[R.integers(0, len(u), (n, 12))].reshape(n, -1), 1); return np.expm1(np.minimum(c.min(1), 0)) * 100, np.expm1(c[:, -1]) * 100


def tabla(nom, quien, lgs, fe, inv):
    me, an = np.array([f[:7] for f in fe]), np.array([f[:4] for f in fe]); n = MEZCLAS // len(lgs); out = {}
    for g in PARTES:
        R = np.random.default_rng(20261229); z = [anios(x, me, R, n, g) for x in lgs]; lo, f = (np.concatenate(v) for v in zip(*z)); out[g] = np.mean(lo <= -8)
        sale(nom, quien, {"parte": g, "invertido_pct": r2(inv * g * 100, 0), "toca_5": r2(np.mean(lo <= -5) * 100, 1), "toca_8": r2(np.mean(lo <= -8) * 100, 1), "cierra_menos5": r2(np.mean(f <= -5) * 100, 1), "cierra_menos8": r2(np.mean(f <= -8) * 100, 1), "resultado_p5_mediana_p95": [r2(v, 1) for v in np.percentile(f, [5, 50, 95])], "cierra_ganando": r2(np.mean(f > 0) * 100, 0)})
    y = [(np.expm1(min(np.cumsum(x[an == a]).min(), 0)) * 100, np.expm1(x[an == a].sum()) * 100) for x in lgs for a in np.unique(an) if (an == a).sum() >= 200]; y = np.array(y)
    sale(nom, quien, "AÑOS REALES, parte 1", {"casos": len(y), "toca_8": r2(np.mean(y[:, 0] <= -8) * 100, 0), "cierra_menos8": r2(np.mean(y[:, 1] <= -8) * 100, 0), "peor_año": r2(y[:, 1].min(), 1)})
    sale(nom, quien, "PARTE MÁXIMA", {"5 de 100": next((g for g in PARTES if out[g] <= .05), None), "10 de 100": next((g for g in PARTES if out[g] <= .10), None)})


def correr(nom, P, fe, reg, en, monto, lo, mitad=(), desde="0"):
    M = K.Mundo(nom, P, fe, reg, en, monto, lo, mitad); z = [cartera(M, "sin_perdedoras", 100 + s) for s in range(SORTEOS)]
    tabla(nom, "reglas", [np.diff(np.log(v)) for v, _, _ in z], fe[lo + 1:], np.mean([i.mean() for _, i, _ in z]))
    C = P["C"]
    with np.errstate(all="ignore"): r = np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))
    tabla(nom, "MANTENER", [np.log1p(r[lo + 1:])], fe[lo + 1:], 1.0); return {}, {m: {"guia_sirve": False} for m in ("hoy", "sin_perdedoras")}, False


if __name__ == "__main__":
    G.correr = correr; t0 = time.time(); G.main(); print("segundos", round(time.time() - t0))
