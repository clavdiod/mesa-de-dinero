"""14/12/2026 (Clau: "revisala, analizá con la historia en qué casos ante pánico subió, para evaluar si comprar o no").
10 años de pánicos de Kostolany (CEDEARs y acciones argentinas en dólares) y rebotes en dólares (acciones argentinas),
cada caso separado por lo que se sabía ese día (mesa/agentes/panico_historia.py). Imprime qué combinaciones tuvieron
ventaja a 3 meses contra comprar en cualquier momento, revisa los casos reales de Clau y guarda los casos en
historia/panicos para que la línea de posiciones los consulte. No imprime la cartera (log público)."""
import bisect, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import gratis
from mesa.datos.gratis import _S
from mesa.agentes import panico_historia as PH
from mesa.agentes import anticipadores as A
from mesa.agentes.fundamentos import _ciks, H
from mesa.agentes.posiciones import tema, APALANCADOS
from mesa.agentes.ficha_frio import COBERTURAS
from mesa.nucleo.config import sector, config

a = almacen_por_defecto()
pan = (a.get("ui/panel") or {}).get("titulos") or {}
TOPE_RP = (config().get("riesgo") or {}).get("riesgo_pais_tope_bancos") or 670
REALES = [("BBAR", "2026-11-27", "acciones", "rebote"), ("NVDA", "2026-11-30", "cedears", "panico"), ("TSM", "2026-11-30", "cedears", "panico"),
          ("NBIS", "2026-12-02", "cedears", "panico"), ("MRVL", "2026-12-03", "cedears", "panico"), ("VIST", "2026-12-03", "cedears", "panico"),
          ("IBIT", "2026-12-04", "cedears", "panico"), ("SPCE", "2026-12-14", "cedears", "panico")]

ced = sorted({t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))
              and t not in COBERTURAS | APALANCADOS} | {r[0] for r in REALES if r[2] == "cedears"})
acc_tk = sorted({t for t, x in pan.items() if x and len(x) > 4 and x[4] == "acciones"} | {"BBAR"})
print(f"universo: {len(ced)} CEDEARs, {len(acc_tk)} acciones")
cik = _ciks()


def sec(t):
    if t not in cik:
        return t, None
    try:
        time.sleep(0.25)
        return t, PH.hechos_sec(_S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]}.json", headers=H, timeout=40).json())
    except Exception:
        return t, None


with ThreadPoolExecutor(4) as ex:
    S = {t: s for t, s in ex.map(sec, ced) if s}
with ThreadPoolExecutor(8) as ex:
    P = {t: v for t, v in zip(ced, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), ced)) if len(v) > 300}
spy = {x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "10y")}
fs_spy = sorted(spy)
acc, merv, rp, _ = A.datos_arg(acc_tk, 10, a)
fs_merv, fs_rp = sorted(merv), sorted(rp)
print(f"CEDEARs con precios {len(P)} (con SEC {len(S)}); acciones {len(acc)}; S&P {len(spy)}; Merval USD {len(merv)}; riesgo país {len(rp)}")


def serie(f):
    return ([x["c"] for x in f], [x.get("h") or x["c"] for x in f], [x.get("l") or x["c"] for x in f],
            [x.get("v") or 0 for x in f], [x["fecha"] for x in f])


def rp_alto(tk, fe):
    if sector(tk) not in ("bancos", "soberanos") or not fs_rp:
        return None
    j = bisect.bisect_right(fs_rp, fe) - 1
    return rp[fs_rp[j]] > TOPE_RP if j >= 0 else None


casos, base_c = [], {"cedears": [], "acciones": []}
reales = {}


def correr(mercado, series, ind, fs_ind):
    for t, f in series.items():
        try:
            c, h, lo, v, fe = serie(f)
            if sum(v) == 0:
                continue
            tm = tema(t) if mercado == "cedears" else (sector(t) or "otros")
            ult = {"panico": -999, "rebote": -999}
            for i in range(60, len(c)):
                fut = i + PH.PLAZO < len(c)
                if fut and i % 5 == 0:
                    rs = PH.resultado(c, h, lo, i, ind, fs_ind, fe)
                    if rs:
                        base_c[mercado].append({"fecha": fe[i], "tk": t, **rs})
                for tipo in (("panico", "rebote") if mercado == "acciones" else ("panico",)):
                    if i - ult[tipo] < 20:
                        continue
                    sig = PH.es_panico(c, v, i) if tipo == "panico" else PH.es_rebote(c, i)
                    if not sig:
                        continue
                    ult[tipo] = i
                    r20, vr = (sig[0], sig[1]) if tipo == "panico" else (sig[1], 1.5)
                    emp = PH.estado_empresa(S.get(t), fe[i]) if mercado == "cedears" else None
                    ir = PH._r(ind, fs_ind, fe[i], 20)
                    rg = PH.rasgos(c, v, i, fe[i], r20, vr, mercado, tipo, emp, ir, tm, rp_alto(t, fe[i]) if mercado == "acciones" else None)
                    if not fut:
                        continue
                    rs = PH.resultado(c, h, lo, i, ind, fs_ind, fe)
                    if rs:
                        casos.append({"tk": t, **{k: x for k, x in rg.items() if x is not None}, **rs})
            # casos reales de Clau: rasgos el día que se propuso (aunque la señal exacta haya sido unos días antes)
            for (rt, rf, rm, rtipo) in REALES:
                if rt == t and rm == mercado:
                    i = bisect.bisect_right(fe, rf) - 1
                    if i < 60:
                        continue
                    r20 = c[i] / c[i - 20] - 1
                    vr = (sum(v[i - 19:i + 1]) / 20) / max(1e-9, sum(v[i - 60:i - 20]) / 40)
                    emp = PH.estado_empresa(S.get(t), fe[i]) if mercado == "cedears" else None
                    rg = PH.rasgos(c, v, i, fe[i], r20, vr, mercado, rtipo, emp, PH._r(ind, fs_ind, fe[i], 20), tm,
                                   rp_alto(t, fe[i]) if mercado == "acciones" else None)
                    reales[rt] = {"rasgos": rg, "desde": round((c[-1] / c[i] - 1) * 100, 1), "eps": (emp or {}).get("eps_12m"),
                                  "r20": round(r20 * 100), "vol": round(vr, 1)}
        except Exception:
            print(f"ERR {t} " + traceback.format_exc()[-300:])


correr("cedears", P, spy, fs_spy)
correr("acciones", acc, merv, fs_merv)
base = {m: PH.resumir(l) for m, l in base_c.items()}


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
print("=== DOS RASGOS CON VENTAJA ===")
from itertools import combinations
for m in ("cedears", "acciones"):
    for tp in ("panico", "rebote"):
        cm = [x for x in casos if x["mercado"] == m and x["tipo"] == tp]
        for k1, k2 in combinations(PH.CLAVES[2:], 2):
            for v1, v2 in {(x.get(k1), x.get(k2)) for x in cm if x.get(k1) is not None and x.get(k2) is not None}:
                sub = [x for x in cm if x.get(k1) == v1 and x.get(k2) == v2]
                s = PH.resumir(sub)
                if s["casos"] >= PH.MIN_CASOS and PH.ventaja(s, base[m])[0]:
                    print("✅ " + lin(f"{m} {tp} {k1}={v1} {k2}={v2}", s))
print("=== POR AÑO (pánico CEDEARs / acciones) ===")
for m in ("cedears", "acciones"):
    por = {}
    for x in casos:
        if x["mercado"] == m and x["tipo"] == "panico":
            por.setdefault(x["fecha"][:4], []).append(x)
    print(m + " | " + " | ".join(f"{y}: {len(l)} {PH.resumir(l)['mediana']:+.0f}%" for y, l in sorted(por.items())))
guardado = {"fecha": date.today().isoformat(), "base": base, "casos": casos}
print("=== CASOS REALES ===")
for tk, x in reales.items():
    ev = PH.evaluar(x["rasgos"], guardado)
    print(f"{tk}: cayó {x['r20']}% vol {x['vol']} eps12m {x['eps']} · rasgos {PH.describir(x['rasgos'], PH.ORDEN)} · "
          f"{'PROPONE' if ev['ok'] else 'NO'}: {ev['motivo']} · grupo: {PH.describir(x['rasgos'], ev['rasgos_usados'])} · {PH.frase(ev)} · desde ese día {x['desde']:+.1f}%")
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
