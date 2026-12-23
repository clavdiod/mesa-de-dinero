"""14/12/2026 (Clau, después de SPCE y de 7 pérdidas seguidas de la línea de posiciones: "revisala, analizá con la historia
en qué casos ante pánico subió, para evaluar si comprar o no").

La línea de posiciones compraba TODO pánico (cae 10%+ en un mes con 1,5 veces el volumen) y todo rebote en dólares porque
"en promedio" rendía. El promedio mezclaba casos muy distintos. Este módulo separa cada caso histórico por lo que se sabía
el día de la compra y mide cuáles tuvieron ventaja de verdad a 3 meses:

- mercado: CEDEAR (precio de EE.UU.) o acción argentina (en dólares CCL).
- gana o pierde plata (ganancia por acción de 12 meses publicada en la SEC hasta ese día) y si emitió 10%+ de acciones en un año.
- motivo: si en el último mes salió un balance (la caída tiene causa en la empresa) y si ese balance vino peor que un año antes.
- contexto: si cayó todo el mercado (S&P o Merval en dólares -5% o más en el mes) o solo el papel.
- tamaño de la caída, volumen, tendencia anterior (venía arriba de su promedio de 200 ruedas), volatilidad.
- valuación: precio/ganancia (cara = más de 40 veces), tema (chips/IA, cripto, energía, metales) y riesgo país en bancos.

Resultado de cada caso: rendimiento a 60 ruedas con comisión, contra el índice en el mismo lapso, y si tocó la alarma de -25%.
Comparación: "comprar en cualquier momento" (cada 5 ruedas, mismo universo). Una combinación tiene VENTAJA solo si
(1) tiene casos suficientes de muchas empresas, (2) le gana a cualquier momento en la mediana y en el promedio, (3) no toca
la alarma más que cualquier momento y (4) le gana en las DOS mitades de la historia (no es un solo año bueno, como 2020).

La línea de posiciones propone un pánico o rebote solo si la combinación más precisa que le corresponde tiene ventaja.
Los casos se guardan en `historia/panicos` (scripts/probar_panico_rasgos.py; la capacitación de los viernes los renueva).
"""
from __future__ import annotations

from datetime import date, timedelta

CLAVE = "historia/panicos"
PLAZO = 60
COM = 1.2           # comisión ida y vuelta, en %
STOP, OBJ = 0.75, 1.20
MIN_CASOS, MIN_PAPELES = 30, 10
VENTAJA_PP = 2.0    # puntos por encima de "cualquier momento" en la mediana
TOPE_PE = 40
MAX_STOP = 20      # de cada 100 casos, como mucho 20 tocaron la alarma de -25%


def _prom(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def _p(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))] if s else 0.0


# ---------- lo que se sabía de la empresa ese día (SEC) ----------
def hechos_sec(j: dict) -> dict:
    """De companyfacts de la SEC: [(publicado, fin, eps trimestral)] y [(publicado, fin, acciones)]."""
    g = (j.get("facts") or {}).get("us-gaap") or {}
    u = lambda k, un: ((g.get(k) or {}).get("units") or {}).get(un) or []
    eps = []
    for x in u("EarningsPerShareDiluted", "USD/shares") or u("EarningsPerShareBasic", "USD/shares"):
        if x.get("start") and x.get("end") and x.get("filed"):
            d = (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days
            if 80 <= d <= 100:
                eps.append((x["filed"], x["end"], x["val"]))
    dei = ((j.get("facts") or {}).get("dei") or {}).get("EntityCommonStockSharesOutstanding") or {}
    acc = [(x["filed"], x["end"], x["val"]) for x in ((dei.get("units") or {}).get("shares") or []) if x.get("filed")]
    from .ganancia12m import CLAVES
    return {"eps": sorted(eps), "acc": sorted(acc), "crudo": {k: g[k] for k in CLAVES if k in g}}


def _eps_12m(s: dict, f: str, q: dict, fins: list[str]) -> float | None:
    """23/12: ganancia de 12 meses de verdad (ver ganancia12m.py). Sin datos crudos, solo suma 4 trimestres si son seguidos."""
    if s.get("crudo"):
        from .ganancia12m import calcular
        memo = s.setdefault("_memo", {})  # se pregunta por muchos días con los mismos balances
        if "_pubs" not in s:
            s["_pubs"] = sorted({x["filed"] for c in s["crudo"].values() for u in (c.get("units") or {}).values() for x in u if x.get("filed")})
        import bisect
        k = bisect.bisect_right(s["_pubs"], f)
        if k not in memo:
            memo[k] = calcular(s["crudo"], f)
        return memo[k]["eps"] if memo[k] else None
    if len(fins) >= 4 and (date.fromisoformat(fins[-1]) - date.fromisoformat(fins[-4])).days <= 290:
        return sum(q[e][1] for e in fins[-4:])
    return None


def estado_empresa(s: dict | None, f: str) -> dict:
    """Con lo publicado hasta la fecha f: eps de 12 meses, pierde, diluye, balance en el último mes y si vino peor."""
    out = {"eps_12m": None, "pierde": None, "diluye": None, "balance_mes": None, "balance_peor": None}
    if not s:
        return out
    q: dict[str, tuple[str, float]] = {}
    for fi, en, v in s.get("eps") or []:
        if fi <= f and en not in q:
            q[en] = (fi, v)
    fins = sorted(q)
    e12 = _eps_12m(s, f, q, fins)
    if e12 is not None:
        out["eps_12m"] = round(e12, 3)
        out["pierde"] = out["eps_12m"] < 0
    if fins:
        ult_pub = max(q[e][0] for e in fins)
        out["balance_mes"] = (date.fromisoformat(f) - date.fromisoformat(ult_pub)).days <= 30
        if len(fins) >= 5:
            # mismo trimestre del año anterior (el fin más cercano a 365 días antes)
            ult = fins[-1]
            prev = min(fins[:-1], key=lambda e: abs((date.fromisoformat(ult) - date.fromisoformat(e)).days - 365))
            if abs((date.fromisoformat(ult) - date.fromisoformat(prev)).days - 365) <= 20:
                out["balance_peor"] = q[ult][1] < q[prev][1]
    ac = [(en, v) for fi, en, v in s.get("acc") or [] if fi <= f]
    if ac:
        en1, v1 = max(ac)
        ant = [v for en, v in sorted(ac) if (date.fromisoformat(en1) - date.fromisoformat(en)).days >= 330]
        if ant and ant[-1] > 0:
            out["diluye"] = v1 / ant[-1] - 1 >= 0.10
    return out


# ---------- señales (las mismas que la línea de posiciones) ----------
def es_panico(c, v, i) -> tuple[float, float] | None:
    """Kostolany: cae 10%+ en 20 ruedas con volumen 1,5 veces (o más) el normal. Devuelve (r20, vol) o None."""
    if i < 60:
        return None
    vb = _prom(v[i - 60:i - 20])
    if vb <= 0:
        return None
    vr = _prom(v[i - 19:i + 1]) / vb
    r = c[i] / c[i - 20] - 1
    if r < -0.60 or vr > 10:
        return None
    return (r, vr) if r <= -0.10 and vr >= 1.5 else None


def es_rebote(c, i) -> tuple[float, float] | None:
    """Rebote en dólares: cae 30%+ desde el máximo de 3 meses y 15%+ en el mes."""
    if i < 60:
        return None
    dd, r20 = c[i] / max(c[i - 59:i + 1]) - 1, c[i] / c[i - 20] - 1
    return (dd, r20) if dd <= -0.30 and r20 <= -0.15 else None


def _r(serie: dict, fs: list[str], f: str, n: int) -> float | None:
    import bisect
    j = bisect.bisect_right(fs, f) - 1
    if j - n < 0:
        return None
    return serie[fs[j]] / serie[fs[j - n]] - 1


def rasgos(c, v, i: int, fecha: str, r20: float, vr: float, mercado: str, tipo: str, emp: dict | None = None,
           indice_r20: float | None = None, tema: str | None = None, rp_alto: bool | None = None) -> dict:
    """Lo que se sabía el día i. c y v: cierres y volúmenes (listas). emp: estado_empresa()."""
    import math
    emp = emp or {}
    mm200 = _prom(c[max(0, i - 220):i - 19]) if i >= 120 else None
    vol = None
    if i >= 130:
        rs = [math.log(c[k] / c[k - 1]) for k in range(max(1, i - 249), i + 1) if c[k - 1] > 0 and c[k] > 0]
        if len(rs) > 100:
            m = _prom(rs)
            vol = (sum((x - m) ** 2 for x in rs) / len(rs)) ** 0.5 * math.sqrt(250)
    pe = None
    if emp.get("eps_12m") and emp["eps_12m"] > 0:
        pe = c[i] / emp["eps_12m"]
    caida = -r20 * 100
    if emp.get("pierde") is None:
        gana = "sin_dato"
    else:
        gana = "pierde_emite" if emp["pierde"] and emp.get("diluye") else "pierde" if emp["pierde"] else "gana"
    if emp.get("balance_mes"):
        motivo = "balance_peor" if emp.get("balance_peor") else "balance"
    elif indice_r20 is not None and indice_r20 <= -0.05:
        motivo = "mercado"
    else:
        motivo = "sin_balance"
    return {
        "fecha": fecha, "mercado": mercado, "tipo": tipo,
        "gana": gana,
        "motivo": motivo,
        "contexto": "cae_mercado" if indice_r20 is not None and indice_r20 <= -0.05 else "solo_papel" if indice_r20 is not None else "sin_dato",
        "caida": "10-20" if caida < 20 else "20-30" if caida < 30 else "30+",
        "volumen": "1,5-2,5" if vr < 2.5 else "2,5+",
        "tendencia": None if mm200 is None else ("venia_suba" if c[i - 20] > mm200 else "venia_baja"),
        "volatil": None if vol is None else vol > 0.60,
        "valuacion": "pierde" if gana in ("pierde", "pierde_emite") else None if pe is None else ("cara" if pe > TOPE_PE else "normal"),
        "tema": tema or "otros",
        "rp_alto": rp_alto,
    }


def resultado(c, h, lo, i: int, indice: dict | None = None, fs_ind: list[str] | None = None, fechas: list[str] | None = None) -> dict | None:
    """A 60 ruedas: rendimiento con comisión (%), contra el índice, y si tocó -25% antes que +20%."""
    if i + PLAZO >= len(c):
        return None
    e = c[i]
    ret = (c[i + PLAZO] / e - 1) * 100 - COM
    ts = next((k for k in range(i + 1, i + PLAZO + 1) if lo[k] <= e * STOP), None)
    to = next((k for k in range(i + 1, i + PLAZO + 1) if h[k] >= e * OBJ), None)
    vs = None
    if indice and fs_ind and fechas:
        import bisect
        j0 = bisect.bisect_right(fs_ind, fechas[i]) - 1
        j1 = bisect.bisect_right(fs_ind, fechas[i + PLAZO]) - 1
        if j0 >= 0 and j1 > j0:
            vs = ret - (indice[fs_ind[j1]] / indice[fs_ind[j0]] - 1) * 100
    return {"ret": round(ret, 2), "vs": None if vs is None else round(vs, 2),
            "stop": ts is not None and (to is None or ts <= to), "obj": to is not None and (ts is None or to < ts)}


# ---------- medir ----------
CLAVES = ("mercado", "tipo", "gana", "motivo", "contexto", "caida", "volumen", "tendencia", "volatil", "valuacion", "tema", "rp_alto")


def resumir(casos: list[dict], corte: str = "2021-06-01") -> dict:
    if not casos:
        return {"casos": 0}
    r = [x["ret"] for x in casos]
    a = [x["ret"] for x in casos if x["fecha"] < corte]
    b = [x["ret"] for x in casos if x["fecha"] >= corte]
    vs = [x["vs"] for x in casos if x.get("vs") is not None]
    return {"casos": len(r), "papeles": len({x.get("tk") for x in casos}), "mediana": round(_p(r, 0.5), 1),
            "promedio": round(_prom(r), 1), "suben": round(sum(1 for x in r if x > 0) / len(r) * 100),
            "stop": round(sum(1 for x in casos if x["stop"]) / len(r) * 100), "peor10": round(_p(r, 0.1)),
            "vs_indice": round(_p(vs, 0.5), 1) if vs else None,
            "mitad1": round(_p(a, 0.5), 1) if len(a) >= 10 else None, "mitad2": round(_p(b, 0.5), 1) if len(b) >= 10 else None,
            "n1": len(a), "n2": len(b)}


def ventaja(seg: dict, base: dict) -> tuple[bool, str]:
    """¿La combinación le gana a comprar en cualquier momento, sube en lo típico, no toca seguido la alarma de -25% y
    funcionó en las dos mitades de la historia?"""
    if seg.get("casos", 0) < MIN_CASOS or seg.get("papeles", 0) < MIN_PAPELES:
        return False, f"pocos casos ({seg.get('casos', 0)})"
    if seg["mediana"] <= 0 or seg["mediana"] < base["mediana"] + VENTAJA_PP:
        return False, f"lo típico fue {seg['mediana']:+.1f}% a 3 meses, contra {base['mediana']:+.1f}% de comprar en cualquier momento"
    if seg["promedio"] < base["promedio"]:
        return False, f"en promedio {seg['promedio']:+.1f}%, contra {base['promedio']:+.1f}% de comprar en cualquier momento"
    if seg["stop"] > MAX_STOP:
        return False, f"tocó la alarma de -25% {seg['stop']} de cada 100 veces (el tope es {MAX_STOP})"
    for k in ("mitad1", "mitad2"):
        b = base.get(k)
        if seg.get(k) is None or seg[k] <= 0 or (b is not None and seg[k] < b):
            return False, "funcionó solo en una parte de la historia (no se sostiene en las dos mitades)"
    return True, f"típico {seg['mediana']:+.1f}% contra {base['mediana']:+.1f}%, alarma {seg['stop']} de cada 100"


# Rasgos con los que se agrupa el caso de hoy: los dos que de verdad separaron los casos en 10 años (14/12/2026).
# - Si cae todo el mercado o solo el papel: CEDEARs con el S&P -5% en el mes, +9,5% típico a 3 meses (suben 72 de 100);
#   cuando cae solo el papel, +0,8% (igual que cualquier momento, +1,2%) y toca la alarma el doble.
# - Si la empresa gana plata: gana +5,2%, pierde +2,2%, pierde y emite acciones -5,4%.
# Con más rasgos los grupos se achican y lo que sale es casualidad (se probaron todos: ver el PR).
ORDEN = ("mercado", "tipo", "gana", "contexto")


def _coincide(x: dict, r: dict, ks) -> bool:
    return all(x.get(k) == r.get(k) for k in ks)


def evaluar(r: dict, guardado: dict | None) -> dict:
    """Junta los casos de la historia que coinciden con el de hoy en los rasgos de ORDEN y mira si ese grupo tuvo ventaja
    (con pocos casos, no hay prueba: no se propone). Devuelve {ok, motivo, seg, rasgos_usados}. Sin historia guardada: no propone (ok False)."""
    if not guardado or not guardado.get("casos"):
        return {"ok": False, "motivo": "todavía no hay prueba histórica guardada de pánicos: no se propone sin prueba", "seg": None, "rasgos_usados": []}
    casos = guardado["casos"]
    base = (guardado.get("base") or {}).get(f"{r.get('mercado')}") or {}
    if not base:
        return {"ok": False, "motivo": "sin comparación contra cualquier momento", "seg": None, "rasgos_usados": []}
    usados: list[str] = []
    elegido = None
    for k in ORDEN:
        if r.get(k) is None:
            return {"ok": False, "motivo": f"falta un dato clave para compararlo con la historia ({k})", "seg": elegido,
                    "rasgos_usados": list(usados)}
        usados.append(k)
        elegido = resumir([x for x in casos if _coincide(x, r, usados)])
    ok, mot = ventaja(elegido, base)
    return {"ok": ok, "motivo": mot, "seg": elegido, "rasgos_usados": usados}


NOMBRE_RASGO = {
    "mercado": {"cedears": "CEDEAR", "acciones": "acción argentina"},
    "tipo": {"panico": "pánico", "rebote": "rebote en dólares"},
    "gana": {"gana": "la empresa gana plata", "pierde": "la empresa pierde plata", "pierde_emite": "pierde plata y emite acciones", "sin_dato": "sin balances"},
    "motivo": {"balance": "cayó después de un balance", "balance_peor": "cayó después de un balance peor que el del año anterior",
               "mercado": "cayó con todo el mercado", "sin_balance": "cayó sin balance ni caída del mercado"},
    "contexto": {"cae_mercado": "el mercado también cae", "solo_papel": "el mercado no cae"},
    "tendencia": {"venia_suba": "venía en suba", "venia_baja": "ya venía en baja"},
    "caida": {"10-20": "cayó 10-20%", "20-30": "cayó 20-30%", "30+": "cayó más de 30%"},
    "valuacion": {"cara": "cara (más de 40 veces su ganancia)", "normal": "precio normal para lo que gana", "pierde": "sin ganancia"},
    "volatil": {True: "muy movediza", False: "no tan movediza"},
}


def frase(ev: dict) -> str:
    s = ev.get("seg") or {}
    if not s:
        return ev.get("motivo") or ""
    return (f"{s['casos']} casos parecidos en 10 años ({s['papeles']} papeles): a 3 meses {s['mediana']:+.1f}% típico, "
            f"subieron {s['suben']} de cada 100, tocaron la alarma de -25% {s['stop']} de cada 100").replace(".", ",")


def describir(r: dict, usados: list[str]) -> str:
    return ", ".join(str(NOMBRE_RASGO.get(k, {}).get(r.get(k), r.get(k))) for k in usados if k not in ("mercado", "tipo"))


def tabla(casos: list[dict], base: dict, min_casos: int = MIN_CASOS) -> list[dict]:
    """Todas las combinaciones de 1 y 2 rasgos con casos suficientes, con su ventaja (para el informe)."""
    from itertools import combinations
    out = []
    for m in ("cedears", "acciones"):
        cm = [x for x in casos if x["mercado"] == m]
        b = base.get(m) or {}
        for n in (1, 2):
            for ks in combinations([k for k in CLAVES if k not in ("mercado",)], n):
                vals = {tuple(x.get(k) for k in ks) for x in cm}
                for v in vals:
                    if any(y is None for y in v):
                        continue
                    sub = [x for x in cm if tuple(x.get(k) for k in ks) == v]
                    s = resumir(sub)
                    if s["casos"] < min_casos:
                        continue
                    ok, mot = ventaja(s, b)
                    out.append({"mercado": m, "rasgos": dict(zip(ks, v)), **s, "ventaja": ok, "por_que": mot})
    return out


def edad_ok(guardado: dict | None, hoy: date, dias: int = 45) -> bool:
    try:
        return bool(guardado) and (hoy - date.fromisoformat(guardado["fecha"])) <= timedelta(days=dias)
    except Exception:
        return False


# ---------- el caso de hoy (lo usa la línea de posiciones) ----------
def _sec_hoy(tk: str) -> dict | None:
    try:
        from .fundamentos import _ciks, H
        from ..datos.gratis import _S
        cik = _ciks().get(tk.upper())
        if not cik:
            return None
        return hechos_sec(_S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", headers=H, timeout=40).json())
    except Exception as ex:
        print(f"[panico_historia] SEC {tk}: {ex}")
        return None


def rasgos_hoy(tk: str, tipo: str, mercado: str, hoy: date, almacen=None, velas_arg=None, ccl: dict | None = None,
               riesgo_pais: float | None = None, tope_rp: float | None = None) -> dict | None:
    """Los mismos rasgos que en la historia, con los datos de hoy. CEDEAR: precio de EE.UU. (1 año), SEC y S&P.
    Acción argentina: velas de la mesa en dólares CCL y Merval en dólares. None si faltan datos."""
    from ..datos import gratis
    fe_h = hoy.isoformat()
    try:
        if mercado == "cedears":
            f = gratis.yahoo_ohlcv(tk.replace(".", "-"), "1y")
            ind = {x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "6mo")}
            emp = estado_empresa(_sec_hoy(tk), fe_h)
            from .posiciones import tema as _tema
            tm = _tema(tk)
            rpa = None
        else:
            import bisect
            from . import anticipadores as A
            fs = sorted(ccl or {})
            f = []
            for x in (velas_arg or [])[-300:]:
                j = bisect.bisect_right(fs, x["fecha"]) - 1
                if j >= 0 and x.get("cierre") and ccl[fs[j]]:
                    f.append({"fecha": x["fecha"], "c": x["cierre"] / ccl[fs[j]], "v": x.get("volumen") or 0})
            ind = A.merval_dolares(A.merval_pesos("6mo", almacen), ccl or {})
            emp = None
            from ..nucleo.config import sector
            tm = sector(tk) or "otros"
            rpa = (riesgo_pais > tope_rp) if (riesgo_pais and tope_rp and tm in ("bancos", "soberanos")) else None
        if len(f) < 80:
            return None
        c, v = [x["c"] for x in f], [x.get("v") or 0 for x in f]
        i = len(c) - 1
        r20 = c[i] / c[i - 20] - 1
        vb = _prom(v[i - 60:i - 20])
        vr = (_prom(v[i - 19:i + 1]) / vb) if vb > 0 else 1.5
        return rasgos(c, v, i, fe_h, r20, vr, mercado, tipo, emp, _r(ind, sorted(ind), fe_h, 20) if ind else None, tm, rpa)
    except Exception as ex:
        print(f"[panico_historia] rasgos {tk}: {ex}")
        return None


def juzgar(tk: str, tipo: str, mercado: str, hoy: date, almacen, **kw) -> dict:
    """¿El caso de hoy se parece a los que en la historia subieron? {ok, motivo, frase, grupo, rasgos}."""
    g = almacen.get(CLAVE) if almacen is not None else None
    r = rasgos_hoy(tk, tipo, mercado, hoy, almacen, **kw)
    if r is None:
        return {"ok": False, "motivo": "no se pudieron leer los datos para compararlo con la historia", "frase": "", "grupo": "", "rasgos": None}
    if g and not edad_ok(g, hoy):
        g = None
    ev = evaluar(r, g)
    return {"ok": ev["ok"], "motivo": ev["motivo"].replace(".", ","), "frase": frase(ev), "grupo": describir(r, ev["rasgos_usados"]),
            "rasgos": r, "seg": ev["seg"]}


# ---------- armar la historia (script y capacitación de los viernes) ----------
def armar(almacen, hoy: date, reales: list[tuple] | None = None) -> tuple[dict, dict]:
    """Baja 10 años (CEDEARs: Yahoo + SEC; acciones: velas .BA en dólares CCL), arma todos los casos de pánico y rebote
    con sus rasgos y su resultado, y la comparación contra cualquier momento. Devuelve (guardado, rasgos de `reales`).
    reales: [(ticker, fecha, mercado, tipo)] para ver qué habría dicho la regla esos días."""
    import bisect
    import time
    from concurrent.futures import ThreadPoolExecutor
    from ..datos import gratis
    from ..datos.gratis import _S
    from . import anticipadores as A
    from .fundamentos import _ciks, H
    from .posiciones import tema, APALANCADOS
    from .ficha_frio import COBERTURAS
    from ..nucleo.config import sector, config
    reales = reales or []
    pan = (almacen.get("ui/panel") or {}).get("titulos") or {}
    tope_rp = (config().get("riesgo") or {}).get("riesgo_pais_tope_bancos") or 670
    ced = sorted({t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))
                  and t not in COBERTURAS | APALANCADOS} | {r[0] for r in reales if r[2] == "cedears"})
    acc_tk = sorted({t for t, x in pan.items() if x and len(x) > 4 and x[4] == "acciones"} | {r[0] for r in reales if r[2] == "acciones"})
    cik = _ciks()

    def sec(t):
        if t not in cik:
            return t, None
        try:
            time.sleep(0.25)
            return t, hechos_sec(_S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]}.json", headers=H, timeout=40).json())
        except Exception:
            return t, None

    with ThreadPoolExecutor(4) as ex:
        S = {t: s for t, s in ex.map(sec, ced) if s}
    with ThreadPoolExecutor(8) as ex:
        P = {t: v for t, v in zip(ced, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), ced)) if len(v) > 300}
    spy = {x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv("SPY", "10y")}
    acc, merv, rp, _ = A.datos_arg(acc_tk, 10, almacen)
    fs_rp = sorted(rp)
    print(f"[panico_historia] CEDEARs {len(P)} (con SEC {len(S)}), acciones {len(acc)}, S&P {len(spy)}, Merval USD {len(merv)}")

    def rp_alto(tk, fe):
        if sector(tk) not in ("bancos", "soberanos") or not fs_rp:
            return None
        j = bisect.bisect_right(fs_rp, fe) - 1
        return rp[fs_rp[j]] > tope_rp if j >= 0 else None

    casos, base_c, out_reales = [], {"cedears": [], "acciones": []}, {}

    def correr(mercado, series, ind):
        fs_ind = sorted(ind)
        for t, f in series.items():
            try:
                c = [x["c"] for x in f]
                h = [x.get("h") or x["c"] for x in f]
                lo = [x.get("l") or x["c"] for x in f]
                v = [x.get("v") or 0 for x in f]
                fe = [x["fecha"] for x in f]
                if sum(v) == 0:
                    continue
                tm = tema(t) if mercado == "cedears" else (sector(t) or "otros")
                ult = {"panico": -999, "rebote": -999}
                for i in range(60, len(c) - PLAZO):
                    if i % 5 == 0:
                        rs = resultado(c, h, lo, i, ind, fs_ind, fe)
                        if rs:
                            base_c[mercado].append({"fecha": fe[i], "tk": t, **rs})
                    for tipo in (("panico", "rebote") if mercado == "acciones" else ("panico",)):
                        if i - ult[tipo] < 20:
                            continue  # un caso por caída, no uno por día
                        sig = es_panico(c, v, i) if tipo == "panico" else es_rebote(c, i)
                        if not sig:
                            continue
                        ult[tipo] = i
                        r20, vr = (sig[0], sig[1]) if tipo == "panico" else (sig[1], 1.5)
                        emp = estado_empresa(S.get(t), fe[i]) if mercado == "cedears" else None
                        rg = rasgos(c, v, i, fe[i], r20, vr, mercado, tipo, emp, _r(ind, fs_ind, fe[i], 20), tm,
                                    rp_alto(t, fe[i]) if mercado == "acciones" else None)
                        rs = resultado(c, h, lo, i, ind, fs_ind, fe)
                        if rs:
                            casos.append({"tk": t, **{k: x for k, x in rg.items() if x is not None}, **rs})
                for (rt, rf, rm, rtipo) in reales:
                    if rt != t or rm != mercado:
                        continue
                    i = bisect.bisect_right(fe, rf) - 1
                    if i < 60:
                        continue
                    r20 = c[i] / c[i - 20] - 1
                    vb = _prom(v[i - 60:i - 20])
                    vr = (_prom(v[i - 19:i + 1]) / vb) if vb > 0 else 0.0
                    emp = estado_empresa(S.get(t), fe[i]) if mercado == "cedears" else None
                    rg = rasgos(c, v, i, fe[i], r20, vr, mercado, rtipo, emp, _r(ind, fs_ind, fe[i], 20), tm,
                                rp_alto(t, fe[i]) if mercado == "acciones" else None)
                    out_reales[rt] = {"rasgos": rg, "desde": round((c[-1] / c[i] - 1) * 100, 1), "eps": (emp or {}).get("eps_12m"),
                                      "r20": round(r20 * 100), "vol": round(vr, 1)}
            except Exception as ex_:
                print(f"[panico_historia] {t}: {ex_}")

    correr("cedears", P, spy)
    correr("acciones", acc, merv)
    guardado = {"fecha": hoy.isoformat(), "base": {m: resumir(l) for m, l in base_c.items()}, "casos": casos,
                "fuente": f"{len(P)} CEDEARs (precio de EE.UU. y balances de la SEC) y {len(acc)} acciones argentinas en dólares, 10 años"}
    return guardado, out_reales
