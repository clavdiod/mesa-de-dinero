"""22/12/2026: ¿la divergencia alcista del RSI aguanta? Mismos datos y reglas que probar_divergencia, cambiando una cosa por vez.
Solo lectura. Variantes: 3, 5, 7 y 10 ruedas a cada lado; mitad más líquida; sin el 1% de los mejores casos; y contra compras el
mismo día de papeles que TAMBIÉN venían de una caída parecida (¿agrega algo o es solo "comprar lo que cayó"?)."""
import bisect

import numpy as np
import probar_divergencia as P


def filas(series, lado, k):
    P.LADO = lado
    d, base = {}, {}
    for tk, v in series.items():
        f = [x[0] for x in v]; o, h, l, c = np.array([x[1:] for x in v], float).T
        caida = np.array([c[i] / c[max(0, i - 59):i + 1].max() - 1 for i in range(len(c))])
        d[tk] = (f, o, h, l, c, caida)
        for i in range(60, len(c) - k - 1):
            base.setdefault(f[i], []).append((caida[i], min(1.0, max(-0.6, c[i + k] / o[i + 1] - 1)) - P.COSTO))
    out = {"alcista": [], "min_sin_div": []}
    for tk, (f, o, h, l, c, caida) in d.items():
        for i, nom in P.senales(l, h, P.rsi(c)):
            if nom not in out or i < 60 or i + k + 1 > len(c) - 1:
                continue
            b = base.get(f[i]) or []
            if len(b) < 5:
                continue
            r = min(1.0, max(-0.6, c[i + k] / o[i + 1] - 1)) - P.COSTO
            par = [y for x, y in b if abs(x - caida[i]) <= 0.05]
            out[nom].append((f[i], r, r - np.mean([y for _, y in b]), r - np.mean(par) if len(par) >= 3 else np.nan))
    return out


def linea(tit, x, col=2):
    x = [y for y in x if not np.isnan(y[col])]
    if len(x) < 30:
        print(f"::notice::{tit}: {len(x)} casos, no alcanza"); return
    e = np.array([y[col] for y in x]) * 100
    lo, hi = P.margen([y[0] for y in x], e)
    print(f"::notice::{tit}: {len(x)} casos, exceso {e.mean():+.2f}% [{lo:+.2f}, {hi:+.2f}] mediana {np.median(e):+.2f}%")


def informe(nombre, series, vol):
    med = np.median([vol[t] for t in series])
    liq = {t: v for t, v in series.items() if vol[t] >= med}
    for k in P.HS:
        for lado in (3, 5, 7, 10):
            r = filas(series, lado, k)
            linea(f"{nombre} {k}r lado {lado} alcista", r["alcista"])
            if lado == 5:
                linea(f"{nombre} {k}r lado 5 alcista contra papeles con caida parecida", r["alcista"], 3)
                linea(f"{nombre} {k}r lado 5 SIN divergencia contra caida parecida", r["min_sin_div"], 3)
                x = sorted(r["alcista"], key=lambda y: y[2]); n = max(1, len(x) // 100)
                linea(f"{nombre} {k}r lado 5 alcista sin el 1% mejor ni el 1% peor", x[n:-n])
                linea(f"{nombre} {k}r lado 5 alcista desde 2022", [y for y in x if y[0] >= "2022"])
        linea(f"{nombre} {k}r lado 5 alcista, mitad mas liquida", filas(liq, 5, k)["alcista"])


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
    for nombre, tks, suf, conv in (("ARG", acc, ".BA", usd), ("CEDEARs", _universo_cedears(a), "", lambda f: 1.0)):
        with ThreadPoolExecutor(6) as ex:
            crudo = list(ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-") + suf, "10y"), tks))
        s, vol = {}, {}
        for t, v in zip(tks, crudo):
            w = P.limpiar(v, conv)
            if len(w) >= 400:
                s[t] = w
                vol[t] = float(np.median([(x.get("v") or 0) * x["c"] / (conv(x["fecha"]) or 1e9) for x in v[-1250:]]))
        informe(nombre, s, vol)


if __name__ == "__main__":
    main()
