"""23/12/2026 (Clau: "probá el histórico y vemos con eso"): ¿desde qué % de lo que opera un papel cuesta más salir?

Solo lectura, sin IOL. Los logs son públicos: no imprime cartera ni capital; la orden es un ejemplo fijo.
Historia de BYMA (data912, acciones y CEDEARs, precio y volumen locales). Cada 5 ruedas se "compra" al cierre, alarma a
2 ATR (5% a 12%, como revision_compra) y se busca el primer día que la toca en 60 ruedas. Se mide:
- salto: cuánto debajo de la alarma ABRIÓ el papel (no hay forma de evitarlo);
- cierre: cuánto debajo de la alarma cerró ese día (lo que le pasa al que no logra salir en el día);
- pesa: qué % de lo operado ESE día hubiera sido la orden.
El % de la orden usa la mediana de 20 ruedas ANTES de comprar. Pesos llevados a dólares CCL para comparar años.
Límite: no se ve el efecto de la propia orden en el precio ni las puntas históricas."""
import bisect
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from mesa.datos import gratis
from mesa.nucleo.almacen import almacen_por_defecto

ORDEN = 250_000
CORTES = [0, 0.1, 0.25, 0.5, 1, 2, 5, 10, 1e9]
P = lambda s: print("::notice::" + s)


def limpiar(v):
    """Desde el último salto de escala (split o cambio de ratio): antes, precio y volumen pueden no ser comparables."""
    v = [x for x in v or [] if x.get("cierre") and x.get("maximo") and x.get("minimo")]
    ini = 0
    for i in range(1, len(v)):
        r = v[i]["cierre"] / v[i - 1]["cierre"]
        if r > 1.8 or r < 0.55:
            ini = i
    return v[ini:]


def salidas(tk, grupo, v, fx, orden_usd):
    c, h, l, o = (np.array([float(x[k] or x["cierre"]) for x in v]) for k in ("cierre", "maximo", "minimo", "apertura"))
    vol = np.array([float(x.get("volumen") or 0) for x in v])
    us = vol * c / np.array([fx(x["fecha"]) for x in v])
    out, vistos = [], set()
    for i in range(25, len(c) - 1, 5):
        prev = us[i - 19:i + 1]
        if (prev > 0).sum() < 10:
            continue
        tip = np.median(prev[prev > 0])
        atr = np.mean(h[i - 13:i + 1] - l[i - 13:i + 1]) / c[i]
        d = min(0.12, max(0.05, 2 * atr))
        al = c[i] * (1 - d)
        for j in range(i + 1, min(i + 61, len(c))):
            if us[j] <= 0:
                continue
            if l[j] <= al:
                if j not in vistos:
                    vistos.add(j)
                    out.append((tk, grupo, v[j]["fecha"], orden_usd / tip * 100, max(0, 1 - o[j] / al) * 100,
                                (1 - c[j] / al) * 100, orden_usd / us[j] * 100, atr * 100))
                break
    return out


def tabla(nombre, R):
    P(f"== {nombre}: {len(R)} salidas, {len({r[0] for r in R})} papeles")
    pct = np.array([r[3] for r in R])
    for a, b in zip(CORTES, CORTES[1:]):
        x = [r for r, k in zip(R, pct) if a <= k < b]
        if len(x) < 30:
            if x:
                P(f"{a:g}-{b:g}%: {len(x)} casos, pocos")
            continue
        s, ci, pe, at = (np.array([r[k] for r in x]) for k in (4, 5, 6, 7))
        # promedio de los promedios por papel, con error por papel (los casos del mismo papel no son independientes)
        por = {}
        for r in x:
            por.setdefault(r[0], []).append(r[4])
        m = np.array([np.mean(z) for z in por.values() if len(z) >= 3])
        ee = m.std(ddof=1) / np.sqrt(len(m)) if len(m) > 2 else float("nan")
        P(f"{a:g}-{'mas' if b > 1e6 else format(b, 'g')}%: {len(x)} casos/{len(por)} papeles · salto prom {s.mean():.2f}% (por papel {m.mean():.2f}±{ee:.2f}) p90 {np.percentile(s, 90):.1f}% "
          f"· salto>3%: {np.mean(s > 3) * 100:.0f}% · cierre prom {ci.mean():.2f}% p90 {np.percentile(ci, 90):.1f}% "
          f"· orden/dia: mediana {np.median(pe):.2f}% p90 {np.percentile(pe, 90):.1f}% · >10% del dia: {np.mean(pe > 10) * 100:.1f}% · ATR {at.mean():.1f}%")


def main():
    a = almacen_por_defecto()
    panel = (a.get("ui/panel") or {}).get("titulos") or {}
    g = {tk: x[4] for tk, x in panel.items() if x and x[0] and x[4] in ("acciones", "cedears")}
    g = {tk: k for tk, k in g.items() if not (tk[-1:] in "DC" and tk[:-1] in g)}
    ccl = gratis.ccl_historico()
    fc = sorted(ccl)
    fx = lambda f: ccl[fc[max(0, bisect.bisect_right(fc, f) - 1)]]
    orden_usd = ORDEN / ccl[fc[-1]]
    P(f"orden de ejemplo ${ORDEN:,} = US${orden_usd:.0f} · CCL {fc[0]} a {fc[-1]} · panel {len(g)} papeles")
    tipo = {"acciones": "stocks", "cedears": "cedears"}
    with ThreadPoolExecutor(6) as ex:
        H = dict(zip(g, ex.map(lambda t: limpiar(gratis.data912_historial(tipo[g[t]], t, panel[t][0])), g)))
    # control de unidades: volumen de data912 contra el guardado por la mesa, mismas fechas
    rel, lotes = [], {}
    for tk, v in H.items():
        k = f"cache/lote/{tk[:1]}"
        if k not in lotes:
            lotes[k] = a.get(k) or {}
        mio = {x["fecha"]: x["volumen"] for x in lotes[k].get(tk) or [] if x.get("volumen") and x.get("fuente") in ("panel", "iol")}
        q = [x["volumen"] / mio[x["fecha"]] for x in v if x.get("volumen") and x["fecha"] in mio]
        if len(q) >= 5:
            rel.append(np.median(q))
    if rel:
        P(f"control: volumen data912 / volumen de la mesa, {len(rel)} papeles: p10 {np.percentile(rel, 10):.2f} mediana {np.median(rel):.2f} p90 {np.percentile(rel, 90):.2f}")
    R, hoy = [], {}
    for tk, v in H.items():
        v = [x for x in v if x["fecha"] >= fc[0]]
        if len(v) < 60:
            continue
        R += salidas(tk, g[tk], v, fx, orden_usd)
        z = [x["volumen"] * x["cierre"] for x in v[-20:] if x.get("volumen")]
        if len(z) >= 10:
            hoy[tk] = ORDEN / np.median(z) * 100
    P(f"historia: {len(H)} pedidos, {sum(1 for v in H.values() if len(v) >= 60)} con 60+ ruedas; fechas {min((r[2] for r in R), default='-')} a {max((r[2] for r in R), default='-')}")
    for k in ("acciones", "cedears"):
        rk = [r for r in R if r[1] == k]
        tabla(k, rk)
        fs = sorted(r[2] for r in rk)
        if fs:
            m = fs[len(fs) // 2]
            tabla(f"{k} hasta {m}", [r for r in rk if r[2] < m])
            tabla(f"{k} desde {m}", [r for r in rk if r[2] >= m])
        n = {t: p for t, p in hoy.items() if g[t] == k}
        P(f"HOY {k}: {len(n)} papeles; una orden de ${ORDEN:,} pasa " + ", ".join(f"{u:g}%: {sum(p > u for p in n.values())}" for u in (0.25, 0.5, 1, 2, 5, 10)))
        P(f"HOY {k} arriba de 1%: " + ", ".join(f"{t} {p:.1f}" for t, p in sorted(n.items(), key=lambda x: x[1]) if p > 1)[:900])


if __name__ == "__main__":
    main()
