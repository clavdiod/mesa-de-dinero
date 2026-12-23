"""Prueba histórica del semáforo previo a la apertura (~2 años, velas de una hora con pre-market de Yahoo).

Lista fija de papeles conocidos: NO es la cartera de nadie (el log es público). Usa la misma función que en vivo.
A las 8:15 solo se cuentan las velas ya terminadas, para no mirar el futuro.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from mesa.agentes import semaforo as sf
from mesa.agentes.adr import ADRS
from mesa.nucleo.reloj import TZ

CED = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "AMD", "MU", "AVGO", "TSM", "INTC", "MELI", "KO", "WMT", "DIS",
       "NFLX", "BA", "JPM", "XOM", "CVX", "PBR", "VALE", "BABA", "PFE", "NKE", "UBER", "PLTR", "COIN", "MSTR", "NU", "VIST", "GLOB", "SPY", "QQQ", "GLD",
       # menos operados
       "ETSY", "BAK", "SID", "GGB", "STNE", "PAGS", "ERJ", "HMY", "CRM", "ADBE", "PYPL", "SBUX", "MCD", "CAT", "DE", "MMM", "BIOX", "ARCO"]
ARG = sorted(set(ADRS.values()))


def filas(sim):
    res = sf.bajar(sim, "730d")
    if not res:
        return sim, None, 0
    velas, hor = sf.leer_velas(res)
    por_dia = {}
    for v in velas:
        por_dia.setdefault(datetime.fromtimestamp(v[0], sf.NY).date().isoformat(), []).append(v)
    dias, out, sin = sorted(por_dia), [], 0
    for i in range(1, len(dias)):
        cerca = [v for d in dias[max(0, i - 2): i + 1] for v in por_dia[d]]
        corte = datetime.fromisoformat(dias[i] + "T07:15:00").replace(tzinfo=TZ)  # vela de 1 h que empezó 7:15 o antes: terminó 8:15
        m, r = sf.medir(cerca, hor, corte), sf.dia_real(cerca, hor, dias[i])
        if r and not m:
            sin += 1
        if m and r and abs(r["apertura"]) < 60:
            out.append({"fecha": dias[i], "tk": sim, "var": m["var"], **r})
    return sim, out, sin


def contar(nombre, fs):
    for u in (1.0, 1.5, 2.0, 3.0):
        r = sf.resumen(fs, u)
        print(f"::notice::{nombre} umbral {u}: {r}")


with ThreadPoolExecutor(6) as ex:
    r = list(ex.map(filas, CED + ARG))
bien = {s: f for s, f, _ in r if f}
print(f"::notice::papeles con historia {len(bien)}/{len(r)}; sin dato a las 8:15: {sum(n for *_, n in r)} días-papel; con dato: {sum(map(len, bien.values()))}")
print("::notice::% de días con dato por ADR argentino: " + ", ".join(f"{s} {round(len(f or []) / max(1, len(f or []) + n) * 100)}" for s, f, n in r if s in ARG))
ced = [x for s in CED for x in bien.get(s, [])]
arg = [x for s in ARG for x in bien.get(s, [])]
contar("CEDEARs", ced)
por = sorted(((k["apertura_igual"], k["parte_mediana"], k["n"], s) for s in CED if (k := sf.resumen(bien.get(s, []), 1.5))["n"]))
print("::notice::por papel, umbral 1.5 (igual lado %, parte %, n): " + ", ".join(f"{s} {a}/{b}/{n}" for a, b, n, s in por))
contar("ADR", arg)
fe = sorted({x["fecha"] for x in ced})
if fe:
    print(f"::notice::desde {fe[0]} hasta {fe[-1]}")
    mitad = fe[len(fe) // 2]
    for n, g in (("1ª mitad", [x for x in ced + arg if x["fecha"] < mitad]), ("2ª mitad", [x for x in ced + arg if x["fecha"] >= mitad]),
                 ("verdes", [x for x in ced + arg if x["var"] > 0]), ("rojas", [x for x in ced + arg if x["var"] < 0])):
        print(f"::notice::{n} umbral 1.5: {sf.resumen(g, 1.5)}")

# control del cierre de referencia: contra el cierre diario oficial
from mesa.datos.gratis import yahoo
difs, dd = [], Counter()
for s in ("AAPL", "MU", "GGAL", "YPF", "SPY"):
    d = dict(yahoo(s, "3mo"))
    res = sf.bajar(s, "3mo")
    if not res or not d:
        continue
    velas, hor = sf.leer_velas(res)
    dd["con_horario" if hor else "sin_horario"] += 1
    for f in sorted({datetime.fromtimestamp(v[0], sf.NY).date().isoformat() for v in velas})[1:]:
        m = sf.medir(velas, hor, datetime.fromisoformat(f + "T07:15:00").replace(tzinfo=TZ))
        if m and m["ref_fecha"] in d:
            difs.append(abs(m["ref"] / d[m["ref_fecha"]] - 1) * 100)
            prev = max((x for x in d if x < f), default=None)
            dd["fecha_ok" if prev == m["ref_fecha"] else "fecha_mal"] += 1
difs.sort()
if difs:
    print(f"::notice::referencia vs cierre oficial: n {len(difs)}, mediana {difs[len(difs)//2]:.3f}%, p95 {difs[int(len(difs)*.95)]:.3f}%, máx {difs[-1]:.3f}% {dict(dd)}")
