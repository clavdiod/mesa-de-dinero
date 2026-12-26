"""26/12/2026 (pedido de Clau, a partir de un tweet): ¿la ganancia en papel de la mesa depende de pocas operaciones?
SOLO LECTURA (escritura bloqueada), sin IOL ni IA. Logs públicos: solo promedios, nada de la cartera.

Definido ANTES de mirar resultados. Operaciones simuladas (sim/posiciones), cada una con la misma plata (se suma el % neto de comisión):
  - el mismo papel comprado el mismo día por varios caminos (o en pesos y en dólares) es UNA operación (promedio).
  - total, sin las 3 mejores, sin las 3 peores (control: sacar solo las buenas siempre baja el número).
  - primer 70% contra último 30% por fecha de entrada.
  - contra el promedio de su grupo en las mismas ruedas (¿habilidad o mercado?).
  - lo que sigue abierto, por si esconde pérdidas.
  - rango del 90% del promedio, sorteando fechas de entrada enteras (las del mismo día no son casos distintos).
Lectura: "pocos datos" con menos de 30 operaciones; "se sostiene" si gana sin las 3 mejores, gana en el último 30% y el rango queda arriba
de 0; "depende de pocas" si gana en total y pierde sin las 3 mejores; "pierde" si el total es negativo; si no, "no probado".
"""
import json
from collections import Counter, defaultdict

import numpy as np

from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import AlmacenWorker, almacen_por_defecto

COM = 1.2
R = np.random.default_rng(20261226)


def ficha(cerr, abiertas):
    n = len(cerr)
    if not n:
        return {"n": 0, "abiertas": len(abiertas)}
    cerr = sorted(cerr, key=lambda x: x["f"])
    g = np.array([x["g"] for x in cerr])
    o = np.sort(g)
    k = int(round(n * 0.7))
    por = defaultdict(list)
    for x in cerr:
        por[x["f"]].append(x["g"])
    b = [np.array(v) for v in por.values()]
    ms = [np.concatenate([b[i] for i in R.integers(0, len(b), len(b))]).mean() for _ in range(2000)] if len(b) > 2 else [np.nan]
    lo, hi = np.percentile(ms, [5, 95])
    ex = [x["ex"] for x in cerr if x["ex"] is not None]
    tot, sin3 = float(g.sum()), float(o[:-3].sum()) if n > 3 else None
    ult = float(g[k:].mean()) if k < n else None
    lec = ("pocos datos" if n < 30 else "pierde" if tot <= 0 else "depende de pocas" if sin3 <= 0 else
           "se sostiene" if ult and ult > 0 and lo > 0 else "no probado")
    r = lambda v, d=1: None if v is None or not np.isfinite(v) else round(float(v), d)
    return {"n": n, "fechas": len(b), "acierto": round(100 * float((g > 0).mean())), "suma": r(tot), "prom": r(g.mean(), 2), "rango90": [r(lo, 2), r(hi, 2)],
            "sin3mejores": r(sin3), "sin3peores": r(o[3:].sum()) if n > 3 else None, "mejores3": [r(v) for v in o[-3:]], "primer70": r(g[:k].mean(), 2),
            "ultimo30": r(ult, 2), "vs_grupo": r(np.mean(ex), 2) if ex else None, "con_grupo": len(ex), "abiertas": len(abiertas),
            "abiertas_prom": r(np.mean([x["g"] for x in abiertas]), 2) if abiertas else None, "lectura": lec}


def main():
    a = almacen_por_defecto()

    def no(*_, **__):
        raise RuntimeError("solo lectura")
    a.put = no
    if isinstance(a, AlmacenWorker):
        a.s.put = a.s.post = a.s.delete = no
    pos = a.get("sim/posiciones") or []
    cache = CacheHistorico(a)
    grupos = {tk: x[4] for tk, x in ((a.get("ui/panel") or {}).get("titulos") or {}).items()}
    serie = defaultdict(dict)
    for tk in cache.indice:
        if grupos.get(tk) in ("acciones", "cedears") and not (tk[-1:] in ("D", "C") and tk[:-1] in grupos):
            serie[grupos[tk]][tk] = {v["fecha"]: v["cierre"] for v in cache.velas(tk) if v.get("cierre")}
    memo = {}

    def mercado(g, d, h):
        if (g, d, h) not in memo:
            xs = [s[h] / s[d] - 1 for s in serie.get(g, {}).values() if d in s and h in s and 0.2 < s[h] / s[d] < 5]
            memo[(g, d, h)] = float(np.mean(xs)) * 100 - COM if len(xs) >= 5 else None
        return memo[(g, d, h)]
    base = lambda t: t[:-1] if t[-1:] in ("D", "C") and t[:-1] in grupos else t
    cerr = [p for p in pos if p["estado"] in ("objetivo", "stop", "plazo") and p.get("ganancia_pct") is not None]
    ab = [p for p in pos if p["estado"] == "abierta" and p.get("ganancia_pct_actual") is not None]
    raras = [p for p in cerr if abs(p["ganancia_pct"]) > 60]
    ok = lambda p: bool(p.get("aprobada") or p.get("origen") == "jefe")

    def unir(ps, campo):
        d = defaultdict(list)
        for p in ps:
            if abs(p[campo]) <= 60:
                d[(base(p["ticker"]), p.get("fecha_entrada") or p["fecha"])].append(p)
        out = []
        for (tk, f), v in d.items():
            m = [mercado(p.get("grupo"), f, p["fecha_cierre"]) if p.get("fecha_cierre") else None for p in v]
            ex = [p[campo] - x for p, x in zip(v, m) if x is not None]
            out.append({"f": f, "g": float(np.mean([p[campo] for p in v])), "ex": float(np.mean(ex)) if ex else None})
        return out

    def pr(t, filtro):
        d = ficha(unir([p for p in cerr if filtro(p)], "ganancia_pct"), unir([p for p in ab if filtro(p)], "ganancia_pct_actual"))
        print("@@" + t + " " + json.dumps(d, ensure_ascii=False), flush=True)
    print("@@datos " + json.dumps({"guardadas": len(pos), "estados": Counter(p["estado"] for p in pos), "desde": min(p["fecha"] for p in pos), "hasta": max(p["fecha"] for p in pos),
                                   "cierre_mas_viejo": min(p["fecha_cierre"] for p in cerr), "raras_afuera": len(raras)}, ensure_ascii=False))
    pr("TOTAL todas", lambda p: True)
    pr("TOTAL aprobadas por la mesa", ok)
    pr("TOTAL no aprobadas", lambda p: not ok(p))
    for c in ("origen", "grupo", "setup"):
        for v, _ in Counter(p.get(c) for p in cerr).most_common(12):
            pr(f"{c}={v}", lambda p, c=c, v=v: p.get(c) == v)
    for v, _ in Counter(x for p in cerr for x in p.get("agentes") or []).most_common():
        pr(f"agente={v}", lambda p, v=v: v in (p.get("agentes") or []))


if __name__ == "__main__":
    main()
