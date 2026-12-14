"""14/12/2026 (SPCE): el pánico de Kostolany en CEDEARs, ¿funciona igual en empresas que pierden plata y emiten acciones?
Para cada pánico (cae 10%+ en 20 ruedas con volumen 1,5 veces) se mira lo que la empresa había publicado en la SEC hasta
ese día: ganancia por acción de 12 meses (pierde / gana) y si la cantidad de acciones creció 10%+ en un año (diluye).
Resultado a 3 meses (60 ruedas) y si tocó la alarma de -25% o el objetivo de +20% antes."""
import time, traceback
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import gratis
from mesa.agentes.fundamentos import _ciks, H, NO_EMPRESA
from mesa.datos.gratis import _S
a = almacen_por_defecto(); COM = 0.012
pan = (a.get("ui/panel") or {}).get("titulos") or {}
uni = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C")) and t not in NO_EMPRESA]
cik = _ciks()
uni = [t for t in uni if t in cik]
print(f"::notice::universo {len(uni)} CEDEARs con datos en la SEC")


def sec(t):
    try:
        time.sleep(0.3)
        j = _S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]}.json", headers=H, timeout=40).json()
    except Exception:
        return t, None
    g = j.get("facts", {}).get("us-gaap", {})
    u = lambda k, un: ((g.get(k) or {}).get("units") or {}).get(un) or []
    eps = []
    for x in u("EarningsPerShareDiluted", "USD/shares") or u("EarningsPerShareBasic", "USD/shares"):
        if x.get("start") and x.get("end") and x.get("filed"):
            d = (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days
            if 80 <= d <= 100:
                eps.append((x["filed"], x["end"], x["val"]))
    acc = [(x["filed"], x["end"], x["val"]) for x in (((j.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}).get("units") or {}).get("shares") or []) if x.get("filed")]
    return t, {"eps": sorted(eps), "acc": sorted(acc)}


def estado(s, f):
    """(pierde, diluye) con lo publicado hasta f."""
    q = {}
    for fi, en, v in s["eps"]:
        if fi <= f and en not in q:
            q[en] = v
    ult = [q[e] for e in sorted(q)][-4:]
    if len(ult) < 4:
        return None
    ac = [(en, v) for fi, en, v in s["acc"] if fi <= f]
    dil = None
    if ac:
        en1, v1 = max(ac)
        ant = [v for en, v in ac if (date.fromisoformat(en1) - date.fromisoformat(en)).days >= 330]
        if ant and ant[-1] > 0:
            dil = v1 / ant[-1] - 1 >= 0.10
    return sum(ult) < 0, dil


with ThreadPoolExecutor(4) as ex:
    S = {t: s for t, s in ex.map(sec, uni) if s}
with ThreadPoolExecutor(8) as ex:
    P = {t: v for t, v in zip(list(S), ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), list(S))) if len(v) > 300}
print(f"::notice::con SEC {len(S)}, con precios {len(P)}")
g = {k: [] for k in ("gana", "pierde", "pierde y diluye", "pierde sin diluir", "sin dato")}
for t, f in P.items():
    try:
        c = np.array([x["c"] for x in f], float); v = np.array([x.get("v") or 0 for x in f], float)
        lo = np.array([x.get("l") or x["c"] for x in f], float); hi = np.array([x.get("h") or x["c"] for x in f], float)
        if v.sum() == 0:
            continue
        ult = -999
        for i in range(60, len(c) - 61):
            if i - ult < 20:
                continue  # un caso por pánico, no uno por día
            vb = v[i - 60:i - 20].mean()
            if vb <= 0:
                continue
            vr = v[i - 19:i + 1].mean() / vb; r = c[i] / c[i - 20] - 1
            if not (r <= -0.10 and vr >= 1.5):
                continue
            ult = i
            fw = c[i + 60] / c[i] - 1 - COM
            stop = c[i] * 0.75; obj = c[i] * 1.20
            ts = next((k for k in range(i + 1, i + 61) if lo[k] <= stop), None)
            to = next((k for k in range(i + 1, i + 61) if hi[k] >= obj), None)
            toca = ts is not None and (to is None or ts <= to)
            e = estado(S[t], f[i]["fecha"])
            caso = (fw, toca, t)
            if e is None:
                g["sin dato"].append(caso); continue
            pi, di = e
            if not pi:
                g["gana"].append(caso); continue
            g["pierde"].append(caso)
            g["pierde y diluye" if di else "pierde sin diluir"].append(caso)
    except Exception:
        print(f"::notice::ERR {t} " + traceback.format_exc()[-200:])
for k, l in g.items():
    if len(l) < 10:
        print(f"::notice::{k}: {len(l)} casos (pocos)"); continue
    fw = np.array([x[0] for x in l]); st = np.mean([x[1] for x in l])
    print(f"::notice::{k}: {len(l)} casos de {len({x[2] for x in l})} empresas · 3 meses mediana {np.median(fw) * 100:+.1f}% · promedio {np.mean(fw) * 100:+.1f}% · suben {np.mean(fw > 0) * 100:.0f}% · peor 10% {np.percentile(fw, 10) * 100:+.0f}% · tocó -25% antes que +20%: {st * 100:.0f}%")
