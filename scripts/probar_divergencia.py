"""22/12/2026 (Clau: "probalo con 10 años"): ¿sirve la divergencia del RSI? Solo lectura: no guarda nada y no usa IOL ni IA.

Regla fijada ANTES de ver resultados (la clásica de TradingView): dos mínimos del RSI(14) con 5 ruedas a cada lado, separados
entre 5 y 60 ruedas. Alcista: el precio hace un mínimo más bajo y el RSI uno más alto. Bajista: al revés, con máximos.
Se conoce recién 5 ruedas después del segundo mínimo; se entra a la apertura de la rueda SIGUIENTE. Costo 1,2%.
Acciones argentinas en dólares CCL; CEDEARs en dólares. Se compara contra:
- el promedio de todos los papeles comprados ese mismo día ("exceso"), así no se confunde con un mercado que subía;
- los mínimos más bajos SIN divergencia: si rinden igual, el RSI no agrega nada.
Margen de error por trimestres (los casos del mismo trimestre se mueven juntos)."""
import bisect
import sys

import numpy as np

COSTO, HS, LADO = 0.012, (20, 63), 5


def rsi(c, n=14):
    d = np.diff(c); up, dn = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    au, ad = up[:n].mean(), dn[:n].mean(); out = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        if i > n:
            au, ad = (au * (n - 1) + up[i - 1]) / n, (ad * (n - 1) + dn[i - 1]) / n
        out[i] = 100 - 100 / (1 + au / ad) if ad > 0 else 100.0
    return out


def senales(l, h, R):
    """[(rueda en que se conoce, nombre)]. Solo mira ruedas ya cerradas."""
    out = []
    for signo, px in ((1, l), (-1, h)):
        ant = None
        for p in range(20, len(R) - LADO):
            w = R[p - LADO:p + LADO + 1] * signo
            if np.isnan(w).any() or w[LADO] > w.min() or (w == w[LADO]).sum() > 1:
                continue
            if ant is not None and 5 <= p - ant <= 60 and px[p] * signo < px[ant] * signo:  # nuevo extremo de precio
                div = R[p] * signo > R[ant] * signo
                if signo == 1:
                    out.append((p + LADO, "alcista" if div else "min_sin_div"))
                    if div and R[ant] < 30:
                        out.append((p + LADO, "alcista_sobrevendida"))
                else:
                    out.append((p + LADO, "bajista" if div else "max_sin_div"))
            ant = p
    return out


def medir(series):
    """series: {ticker: [(fecha, apertura, maximo, minimo, cierre)]}"""
    casos, base = {}, {k: {} for k in HS}
    datos = {}
    for tk, v in series.items():
        a = np.array([x[1:] for x in v], float); f = [x[0] for x in v]
        o, h, l, c = a.T
        datos[tk] = (f, o, h, l, c)
        for k in HS:
            for i in range(60, len(c) - k - 1):
                r = min(1.0, max(-0.6, c[i + k] / o[i + 1] - 1)) - COSTO
                base[k].setdefault(f[i], []).append(r)
    prom = {k: {f: float(np.mean(x)) for f, x in d.items() if len(x) >= 5} for k, d in base.items()}
    for tk, (f, o, h, l, c) in datos.items():
        for i, nom in senales(l, h, rsi(c)):
            for k in HS:
                if i < 60 or i + k + 1 > len(c) - 1 or f[i] not in prom[k]:
                    continue
                r = min(1.0, max(-0.6, c[i + k] / o[i + 1] - 1)) - COSTO
                casos.setdefault((nom, k), []).append((f[i], r, r - prom[k][f[i]], l[i + 1:i + k + 1].min() / o[i + 1] - 1 <= -0.25))
    return casos, prom


def margen(fechas, xs, n=2000):
    rng = np.random.default_rng(0); g = {}
    for f, x in zip(fechas, xs):
        g.setdefault(f[:4] + str((int(f[5:7]) - 1) // 3), []).append(x)
    s, m = np.array([sum(v) for v in g.values()]), np.array([len(v) for v in g.values()])
    ix = rng.integers(0, len(s), (n, len(s)))
    return np.percentile(s[ix].sum(1) / m[ix].sum(1), [2.5, 97.5])


def informe(nombre, series, p=print):
    casos, prom = medir(series)
    fs = sorted(prom[20]); p(f"::notice::{nombre}: {len(series)} papeles, {fs[0]} a {fs[-1]}")
    for k in HS:
        b = np.array(list(prom[k].values())) * 100
        p(f"::notice::{nombre} {k}r cualquier momento: {b.mean():+.2f}%")
        for nom in ("alcista", "alcista_sobrevendida", "min_sin_div", "bajista", "max_sin_div"):
            x = casos.get((nom, k)) or []
            if len(x) < 30:
                p(f"::notice::{nombre} {k}r {nom}: {len(x)} casos, no alcanza"); continue
            r, e = np.array([y[1] for y in x]) * 100, np.array([y[2] for y in x]) * 100
            lo, hi = margen([y[0] for y in x], e)
            anios = {}
            for y, z in zip(x, e): anios.setdefault(y[0][:4], []).append(z)
            med = sorted(y[0] for y in x)[len(x) // 2]
            m1, m2 = np.mean([z for y, z in zip(x, e) if y[0] < med]), np.mean([z for y, z in zip(x, e) if y[0] >= med])
            an = [np.mean(v) for v in anios.values() if len(v) >= 5]
            p(f"::notice::{nombre} {k}r {nom}: {len(x)} casos · neto {r.mean():+.2f}% (mediana {np.median(r):+.2f}%) · suben {np.mean(r > 0) * 100:.0f}% · "
              f"mejor cuarto {np.percentile(r, 75):+.1f}% peor cuarto {np.percentile(r, 25):+.1f}% · tocó -25% {np.mean([y[3] for y in x]) * 100:.0f}% · "
              f"EXCESO {e.mean():+.2f}% [{lo:+.2f}, {hi:+.2f}] mediana {np.median(e):+.2f}% · mitades {m1:+.2f}/{m2:+.2f} · años a favor {sum(1 for z in an if z > 0)}/{len(an)}")


def limpiar(v, conv=lambda f: 1.0):
    """Precios en dólares; si hay un salto de 2,5 veces de un día a otro (split mal ajustado) se queda con lo posterior."""
    out = []
    for x in v or []:
        d = conv(x["fecha"])
        if not d or not x.get("c"):
            continue
        if out and not (0.4 < x["c"] / d / out[-1][4] < 2.5):
            out = []
        o = x.get("o") or x["c"]
        out.append((x["fecha"], o / d, max(x["h"], o, x["c"]) / d, min(x["l"], o, x["c"]) / d, x["c"] / d))
    return out


def main():
    from concurrent.futures import ThreadPoolExecutor
    from mesa.cierre import _universo_cedears
    from mesa.datos import gratis
    from mesa.nucleo.almacen import almacen_por_defecto
    a = almacen_por_defecto()
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    ccl = gratis.ccl_historico(); fc = sorted(ccl)

    def usd(f):
        i = bisect.bisect_right(fc, f) - 1
        return ccl[fc[i]] if i >= 0 else None
    acc = sorted(t for t, x in panel.items() if x and x[4] == "acciones")
    ced = _universo_cedears(a)
    for nombre, tks, suf, conv in (("ARG", acc, ".BA", usd), ("CEDEARs", ced, "", lambda f: 1.0)):
        with ThreadPoolExecutor(6) as ex:
            crudo = list(ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-") + suf, "10y"), tks))
        s = {t: w for t, v in zip(tks, crudo) if len(w := limpiar(v, conv)) >= 400}
        print(f"::notice::{nombre}: pedidos {len(tks)}, con historia {sum(1 for v in crudo if v)}, usados {len(s)}")
        informe(nombre, s)


if __name__ == "__main__" and "--azar" not in sys.argv:
    main()
