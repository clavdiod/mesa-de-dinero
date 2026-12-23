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
    res = sf.bajar(sim, sf.HISTORIA)
    return sim, [{"tk": sim, **x} for x in sf.historia(*sf.leer_velas(res))] if res else None


def contar(nombre, fs):
    for u in (1.0, 1.5, 2.0, 3.0):
        r = sf.resumen(fs, u)
        print(f"::notice::{nombre} umbral {u}: {r}")


with ThreadPoolExecutor(6) as ex:
    r = list(ex.map(filas, CED + ARG))
bien = {s: f for s, f in r if f}
print(f"::notice::papeles con historia {len(bien)}/{len(r)}; días-papel {sum(map(len, bien.values()))}")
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

    # el filtro por papel, sin trampa: elige con la 1ª mitad y se mide en la 2ª
    ok = [s for s in CED if s in bien and sf.confiable([x for x in bien[s] if x["fecha"] < mitad], 1.5)]
    no = [s for s in CED if s in bien and s not in ok]
    for n, g in (("pasan el filtro", ok), ("no lo pasan", no)):
        print(f"::notice::{n} (elegidos con la 1ª mitad, medidos en la 2ª): {sf.resumen([x for s in g for x in bien[s] if x['fecha'] >= mitad], 1.5)}")
    print("::notice::hoy NO pasarían: " + ", ".join(s for s in CED if s in bien and not sf.confiable(bien[s], 1.5)))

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
