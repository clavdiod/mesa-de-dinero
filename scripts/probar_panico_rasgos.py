"""14/12/2026 (Clau: "revisala, analizá con la historia en qué casos ante pánico subió, para evaluar si comprar o no").
10 años de pánicos de Kostolany (CEDEARs y acciones argentinas en dólares) y rebotes en dólares (acciones argentinas),
cada caso separado por lo que se sabía ese día (mesa/agentes/panico_historia.py). Imprime qué combinaciones tuvieron
ventaja a 3 meses contra comprar en cualquier momento, revisa los casos reales de Clau y guarda los casos en
historia/panicos para que la línea de posiciones los consulte. No imprime la cartera (log público)."""
from datetime import date
from itertools import combinations
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import gratis
from mesa.agentes import panico_historia as PH

a = almacen_por_defecto()
REALES = [("BBAR", "2026-11-27", "acciones", "rebote"), ("NVDA", "2026-11-30", "cedears", "panico"), ("TSM", "2026-11-30", "cedears", "panico"),
          ("NBIS", "2026-12-02", "cedears", "panico"), ("MRVL", "2026-12-03", "cedears", "panico"), ("VIST", "2026-12-03", "cedears", "panico"),
          ("IBIT", "2026-12-04", "cedears", "panico"), ("SPCE", "2026-12-14", "cedears", "panico")]
guardado, reales = PH.armar(a, date.today(), REALES)
casos, base = guardado["casos"], guardado["base"]
spy = {x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "10y")}
fs_spy = sorted(spy)


def lin(nombre, s):
    if not s.get("casos"):
        return f"{nombre}: sin casos"
    return (f"{nombre}: {s['casos']} casos/{s['papeles']} papeles · típico {s['mediana']:+.1f}% · prom {s['promedio']:+.1f}% · suben {s['suben']}% "
            f"· alarma -25% {s['stop']}% · peor10 {s['peor10']:+d}% · vs índice {s['vs_indice']} · mitades {s['mitad1']}/{s['mitad2']} ({s['n1']}/{s['n2']})")


print("=== CUALQUIER MOMENTO ===")
for m, s in base.items():
    print(lin(m, s))
print("=== TODOS LOS CASOS ===")
for m in ("cedears", "acciones"):
    for tp in ("panico", "rebote"):
        sub = [x for x in casos if x["mercado"] == m and x["tipo"] == tp]
        if sub:
            s = PH.resumir(sub); ok, mot = PH.ventaja(s, base[m])
            print(("✅ " if ok else "❌ ") + lin(f"{m} {tp}", s))
print("=== UN RASGO ===")
for m in ("cedears", "acciones"):
    for tp in ("panico", "rebote"):
        cm = [x for x in casos if x["mercado"] == m and x["tipo"] == tp]
        if not cm:
            continue
        for k in PH.CLAVES[2:]:
            for val in sorted({str(x.get(k)) for x in cm if x.get(k) is not None}):
                sub = [x for x in cm if str(x.get(k)) == val]
                if len(sub) < 15:
                    continue
                s = PH.resumir(sub); ok, mot = PH.ventaja(s, base[m])
                print(("✅ " if ok else "❌ ") + lin(f"{m} {tp} {k}={val}", s))
print("=== GRUPOS QUE USA LA REGLA (mercado, tipo, gana, cae el mercado) ===")
grupos = {}
for x in casos:
    grupos.setdefault(tuple(x.get(k) for k in PH.ORDEN), []).append(x)
for g, l in sorted(grupos.items(), key=lambda kv: str(kv[0])):
    if len(l) >= 15:
        s_ = PH.resumir(l); ok, mot = PH.ventaja(s_, base[g[0]])
        meses = len({x["fecha"][:7] for x in l})
        print(("✅ " if ok else "❌ ") + lin(" ".join(str(y) for y in g), s_) + f" · {meses} meses distintos · " + mot)
        if ok:
            print("   por año: " + " | ".join(f"{y}: {len(z)} {PH.resumir(z)['mediana']:+.0f}%" for y, z in sorted(
                {y: [x for x in l if x["fecha"][:4] == y] for y in {x["fecha"][:4] for x in l}}.items())))
print("=== POR AÑO (pánico CEDEARs / acciones) ===")
for m in ("cedears", "acciones"):
    por = {}
    for x in casos:
        if x["mercado"] == m and x["tipo"] == "panico":
            por.setdefault(x["fecha"][:4], []).append(x)
    print(m + " | " + " | ".join(f"{y}: {len(l)} {PH.resumir(l)['mediana']:+.0f}%" for y, l in sorted(por.items())))
print("=== CASOS REALES ===")
for tk, x in reales.items():
    ev = PH.evaluar(x["rasgos"], guardado)
    print(f"{tk}: cayó {x['r20']}% vol {x['vol']} eps12m {x['eps']} · rasgos {PH.describir(x['rasgos'], PH.ORDEN)} · "
          f"{'PROPONE' if ev['ok'] else 'NO'}: {ev['motivo']} · grupo: {PH.describir(x['rasgos'], ev['rasgos_usados'])} · {PH.frase(ev)} · desde ese día {x['desde']:+.1f}%")
print(guardado["fuente"])
try:
    a.put(PH.CLAVE, guardado)
    print(f"guardado {PH.CLAVE}: {len(casos)} casos")
except Exception as e:
    print(f"no se pudo guardar: {e}")
print("=== CEDEARs: todas las combinaciones de 2 rasgos (30+ casos), de mejor a peor ===")
cm = [x for x in casos if x["mercado"] == "cedears"]
filas = []
for k1, k2 in combinations(PH.CLAVES[2:], 2):
    for v1, v2 in {(x.get(k1), x.get(k2)) for x in cm if x.get(k1) is not None and x.get(k2) is not None}:
        sub = [x for x in cm if x.get(k1) == v1 and x.get(k2) == v2]
        if len(sub) >= 30:
            s = PH.resumir(sub)
            filas.append((s["mediana"], ("✅ " if PH.ventaja(s, base["cedears"])[0] else "❌ ") + lin(f"{k1}={v1} {k2}={v2}", s)))
for _, l in sorted(filas, reverse=True)[:45]:
    print(l)
print("...")
for _, l in sorted(filas)[:15]:
    print(l)
print("=== CEDEARs cuando cae todo el mercado: por rasgo ===")
cmm = [x for x in cm if x.get("contexto") == "cae_mercado"]
for k in ("gana", "tendencia", "caida", "valuacion", "volatil", "motivo"):
    for val in sorted({str(x.get(k)) for x in cmm if x.get(k) is not None}):
        sub = [x for x in cmm if str(x.get(k)) == val]
        if len(sub) >= 20:
            s = PH.resumir(sub); print(("✅ " if PH.ventaja(s, base["cedears"])[0] else "❌ ") + lin(f"cae_mercado {k}={val}", s))
print("=== S&P (SPY) cuando cae 5%+ en el mes, a 3 meses ===")
c_, fe_ = [spy[f] for f in fs_spy], fs_spy
sp_c = []
ult = -99
for i in range(20, len(c_) - 60):
    if c_[i] / c_[i - 20] - 1 <= -0.05 and i - ult >= 20:
        ult = i
        sp_c.append({"fecha": fe_[i], "tk": "SPY", "ret": (c_[i + 60] / c_[i] - 1) * 100 - PH.COM,
                     "stop": min(c_[i + 1:i + 61]) <= c_[i] * 0.75, "vs": 0})
print(lin("SPY cae 5%+", PH.resumir(sp_c)) if sp_c else "sin casos")
