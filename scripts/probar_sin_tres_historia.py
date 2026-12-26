"""26/12/2026 (Clau: "fijate con la historia"): las compras que la mesa hace en papel, rehechas con años de precios. SOLO LECTURA, sin IOL ni IA.
CEDEARs: 5 años, precio de EE.UU. en dólares. Acciones argentinas: 10 años en dólares CCL.

Usa la función real de la mesa (oportunidades.detectar) día por día, viendo solo lo anterior. Compra al cierre del día de la señal; sale en el stop
(si abre más abajo, a la apertura), en el objetivo o al vencer; si el mismo día toca los dos, stop. Comisión 1,2%. No repite la misma idea abierta.
No se pueden rehacer: "CEDEAR barato por dólar implícito", "La historia acompaña", el filtro de Riesgo ni la aprobación del Comité.
Medidas (definidas antes de mirar): sin las 3 mejores, sin el mejor 5%, sin los 3 mejores meses (con miles de casos, sacar 3 no dice nada),
primer 70% contra último 30%, contra el promedio de su grupo en las mismas ruedas, rango del 90% sorteando meses enteros.
RESULTADO (corridas 52011012753 en papel y 52011215424 historia), promedio neto por operación:
  CEDEARs 5 años (4.867): quiebre -0,51, rebote en soporte -1,19, retroceso a la media -0,78. Argentinas 10 años (6.912): +0,06, -2,05 y -2,56.
  Ninguna se sostiene; rebote en soporte pierde todos los años en los dos grupos.
  En papel: 591 cerradas -1,92; aprobadas por la mesa 58, +1,93 (rango -0,44 a 5,17) y casi nada sin las 3 mejores (suma 111,9 -> 7,9).
"""
import json, sys
from collections import defaultdict
from datetime import date
from multiprocessing import Pool

import numpy as np

from mesa.agentes import oportunidades as O
from mesa.nucleo import calc
from mesa.nucleo.contexto import Contexto

COM = 1.2


class Cache:
    def __init__(self, ser):
        self.s, self.h, self.indice = ser, {}, {}

    def velas(self, tk):
        i = self.h.get(tk)
        return self.s[tk][max(0, i - 260):i] if i else []


def operaciones(ser, grupo):
    O.calc = type("C", (), {**{k: staticmethod(getattr(calc, k)) for k in ("atr", "rsi", "sma", "soporte_cercano", "resistencia_cercana")},
                            "patrones_parecidos": staticmethod(lambda *a, **k: {"casos": 0, "horizontes": {}})})
    O.riesgo = type("R", (), {"evaluar": staticmethod(lambda *a, **k: {"ok": True, "avisos": [], "motivos": []})})
    pos = {tk: {v["fecha"]: i for i, v in enumerate(vs)} for tk, vs in ser.items()}
    fechas = sorted({v["fecha"] for vs in ser.values() for v in vs})
    c, abiertas, out = Cache(ser), {}, []
    for f in fechas[210:]:
        for k, p in list(abiertas.items()):
            i = pos[p["tk"]].get(f)
            if i is None:
                continue
            v, sal = ser[p["tk"]][i], None
            if v["minimo"] <= p["stop"]:
                sal = min(p["stop"], v["apertura"])
            elif v["maximo"] >= p["obj"]:
                sal = p["obj"]
            elif f >= p["vence"]:
                sal = v["cierre"]
            if sal:
                out.append({**p, "fin": f, "g": (sal / p["ent"] - 1) * 100 - COM})
                del abiertas[k]
        c.h, panel = {}, []
        for tk in ser:
            i = pos[tk].get(f)
            if i and i >= 200 and (ser[tk][i].get("volumen") or 0) > 0:
                v = ser[tk][i]
                c.h[tk] = i
                panel.append({"simbolo": tk, "ultimo": v["cierre"], "volumen": v["volumen"]})
        c.indice = c.h
        if not panel:
            continue
        for lista in O.detectar(Contexto(date.fromisoformat(f), "17:00", {grupo: panel}, cache=c), {}, set()).values():
            for o in lista:
                k = (o["ticker"], o["setup"])
                if k not in abiertas and o["plan"]["entrada"] > 0:
                    abiertas[k] = {"tk": o["ticker"], "setup": o["setup"], "f": f, "ent": o["plan"]["entrada"], "stop": o["plan"]["stop"], "obj": o["plan"]["objetivo"], "vence": o["plan"]["vence"]}
    return [x for x in out if abs(x["g"]) < 95], fechas


def ficha(xs):
    R = np.random.default_rng(20261226)
    n = len(xs)
    if n < 30:
        return {"n": n, "lectura": "pocos datos"}
    xs = sorted(xs, key=lambda x: x["f"])
    g = np.array([x["g"] for x in xs]); e = np.array([x["g"] - x["m"] for x in xs]); o = np.sort(g); k = int(n * 0.7)
    mes = defaultdict(list)
    for x, ei in zip(xs, e):
        mes[x["f"][:7]].append((x["g"], ei))
    ms = [np.array(v) for v in mes.values()]
    b = [np.concatenate([ms[i] for i in R.integers(0, len(ms), len(ms))]).mean(0) for _ in range(2000)]
    lo, hi = np.percentile(b, [5, 95], axis=0)
    sm = sorted(ms, key=lambda v: v[:, 0].sum())[:-3]
    anio = defaultdict(list)
    for x in xs:
        anio[x["f"][:4]].append(x["g"])
    r = lambda v: round(float(v), 2)
    return {"n": n, "meses": len(ms), "acierto": round(100 * float((g > 0).mean())), "gana": r(g[g > 0].mean()), "pierde": r(g[g <= 0].mean()), "prom": r(g.mean()), "rango90": [r(lo[0]), r(hi[0])],
            "sin3": r(o[:-3].mean()), "sin5pct": r(o[: n - max(1, n // 20)].mean()), "sin5pct_peores": r(o[max(1, n // 20):].mean()), "sin3meses": r(np.concatenate(sm)[:, 0].mean()) if sm else None,
            "primer70": r(g[:k].mean()), "ultimo30": r(g[k:].mean()), "vs_grupo": r(e.mean()), "vs_grupo_rango90": [r(lo[1]), r(hi[1])], "vs_grupo_ultimo30": r(e[k:].mean()),
            "ruedas": r(np.mean([x["d"] for x in xs])), "por_anio": {a: [len(v), r(np.mean(v))] for a, v in sorted(anio.items())}}


def correr(cual):
    from mesa.datos import gratis
    a_v = lambda f: [{"fecha": x["fecha"], "cierre": x["c"], "maximo": x["h"], "minimo": x["l"], "apertura": x.get("o") or x["c"], "volumen": x.get("v") or 0} for x in f]
    uni = {u: gratis._S.get(f"https://data912.com/live/{u}", timeout=30).json() for u in ("arg_stocks", "arg_cedears")}
    if cual == "acciones":
        from mesa.agentes.anticipadores import datos_arg
        t = {str(x["symbol"]).upper() for x in uni["arg_stocks"]}
        t = sorted({x for x in t if not (x[-1] in "DCB" and x[:-1] in t)} - {"TECOD", "TGN4D", "TGSUD"})
        ser = {k: a_v(v) for k, v in datos_arg(t, 10, None)[0].items()}
    else:
        from concurrent.futures import ThreadPoolExecutor
        from mesa.agentes.ficha_frio import COBERTURAS
        m = {str(x["symbol"]).upper(): float(x.get("v") or 0) * float(x.get("c") or 0) for x in uni["arg_cedears"]}
        t = [x for x in m if x.isalpha() and not (x[-1] in "DCB" and x[:-1] in m) and x not in COBERTURAS]
        t = sorted(sorted(t, key=lambda x: -m[x])[:100])
        with ThreadPoolExecutor(6) as ex:
            ser = {k: a_v(v) for k, v in zip(t, ex.map(lambda s: gratis.yahoo_ohlcv(s.replace(".", "-"), "5y"), t)) if len(v) > 320}
    ops, fechas = operaciones(ser, cual)
    ix = {f: i for i, f in enumerate(fechas)}
    M = np.full((len(fechas), len(ser)), np.nan)
    for j, vs in enumerate(ser.values()):
        for v in vs:
            M[ix[v["fecha"]], j] = v["cierre"]
    memo = {}
    for x in ops:
        k = (x["f"], x["fin"])
        if k not in memo:
            z = M[ix[k[1]]] / M[ix[k[0]]]
            memo[k] = float(np.nanmean(z[(z > 0.2) & (z < 5)]) - 1) * 100 - COM
        x["m"], x["d"] = memo[k], ix[x["fin"]] - ix[x["f"]]
    out = [("@@" + cual, {"papeles": len(ser), "desde": fechas[210], "hasta": fechas[-1], "operaciones": len(ops)}), (f"@@{cual} TODAS", ficha(ops))]
    for s in sorted({x["setup"] for x in ops}):
        out.append((f"@@{cual} {s}", ficha([x for x in ops if x["setup"] == s])))
    return out


if __name__ == "__main__":
    with Pool(2) as p:
        for r in p.imap_unordered(correr, ("acciones", "cedears")):
            for t, d in r:
                print(t, json.dumps(d, ensure_ascii=False), flush=True)
