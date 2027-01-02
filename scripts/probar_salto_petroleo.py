"""SOLO PRUEBA (no toca la mesa). Que hicieron petroleras, bancos argentinos y el S&P despues de un salto fuerte del Brent.
Definido antes de ver resultados:
- Salto: Brent sube >=7% (principal) o >=5% (control) en el dia y el WTI confirma con >=3%. Al menos 20 ruedas entre saltos.
- Compra al cierre del dia del salto (E0) o al cierre siguiente (E1). Se mide a 5, 10 y 20 ruedas, en dolares, sin dividendos.
- Se compara con cualquier dia del mismo periodo (10.000 sorteos) y contra SPY. Comision ida y vuelta: 1,2%.
- Corte: Brent arriba de su media de 100 ruedas (susto de oferta) o abajo (rebote despues de un derrumbe).
Datos: Yahoo, gratis. Sin IOL."""
import random
import statistics as st
from mesa.datos.gratis import yahoo

PAPELES = ["YPF", "VIST", "TGS", "PAM", "GGAL", "BMA", "BBAR", "SUPV", "SPY", "XOM", "CVX", "DAL"]
COM = 1.2
random.seed(7)

def saltos(umbral):
    b, w = yahoo("BZ=F", "max"), yahoo("CL=F", "max")
    wd = {w[i][0]: (w[i][1] / w[i-1][1] - 1) * 100 for i in range(1, len(w)) if w[i-1][1] > 0}
    out, ult = [], -99
    for i in range(100, len(b)):
        v = (b[i][1] / b[i-1][1] - 1) * 100
        if v >= umbral and wd.get(b[i][0], 0) >= 3 and i - ult >= 20:
            m = sum(x[1] for x in b[i-100:i]) / 100
            out.append((b[i][0], round(v, 1), b[i-1][1] >= m)); ult = i
    return out, b

def ret(s, i, n):
    return (s[i+n][1] / s[i][1] - 1) * 100 if 0 <= i and i + n < len(s) else None

def linea(nom, xs, base):
    if len(xs) < 4:
        return f"{nom}: n={len(xs)} (pocos) {[round(x,1) for x in xs]}"
    m = st.mean(xs)
    p = sum(st.mean(random.sample(base, len(xs))) >= m for _ in range(10000)) / 10000
    o = sorted(xs)
    return (f"{nom}: n={len(xs)} prom={m:+.1f} neto={m-COM:+.1f} med={st.median(xs):+.1f} suben={100*sum(x>0 for x in xs)/len(xs):.0f}% "
            f"peor={o[0]:+.1f} mejor={o[-1]:+.1f} | cualquier dia prom={st.mean(base):+.1f} med={st.median(base):+.1f} | azar>= {p:.3f}")

series = {t: yahoo(t, "max") for t in PAPELES}
for t, s in series.items():
    print(t, len(s), s[0][0] if s else None, s[-1] if s else None)
for umbral in (7, 5):
    ev, b = saltos(umbral)
    print(f"\n##### Brent >= {umbral}% : {len(ev)} saltos (Brent desde {b[0][0]} hasta {b[-1]})")
    print([(f, v, "arriba" if a else "abajo") for f, v, a in ev])
    for corte in ("todos", "arriba", "abajo"):
        fs = [f for f, _, a in ev if corte == "todos" or a == (corte == "arriba")]
        for ent in (0, 1):
            for n in ((5, 10, 20) if corte == "todos" else (10, 20)):
                print(f"\n== {umbral}% {corte} entrada E{ent} a {n} ruedas")
                for t, s in series.items():
                    ix = {x[0]: i for i, x in enumerate(s)}
                    xs = [ret(s, ix[f] + ent, n) for f in fs if f in ix]
                    xs = [x for x in xs if x is not None]
                    ini = max(0, next((i for i, x in enumerate(s) if x[0] >= b[100][0]), 0))
                    base = [ret(s, i, n) for i in range(ini, len(s) - n)]
                    print(linea(t, xs, base))
    print("\n-- detalle E0 a 20 ruedas por salto")
    for f, v, a in ev:
        fila = []
        for t in ("YPF", "VIST", "TGS", "GGAL", "SUPV", "SPY"):
            ix = {x[0]: i for i, x in enumerate(series[t])}
            r0 = ret(series[t], ix[f] - 1, 1) if f in ix and ix[f] else None
            r = ret(series[t], ix[f], 20) if f in ix else None
            fila.append(f"{t} dia {r0:+.1f} / 20r {r:+.1f}" if r is not None and r0 is not None else f"{t} s/d")
        print(f, f"{v:+.1f}", "arriba" if a else "abajo", " | ".join(fila))
