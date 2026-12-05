"""05/12 (Clau: "si le sirve a los analistas está bien"): prueba histórica de las reglas de salida de la mesa.

Idea tomada del backtesting (StrategyQuant y parecidos), pero con las reglas de ESTA mesa: se toman las mismas entradas
que propone la línea de posiciones (rebote en dólares, pánico de Kostolany, o un día cualquiera) en 10 años de acciones
argentinas (en dólares CCL) y CEDEARs, y para cada entrada se prueba cómo habría terminado con cada regla de salida:

- plan_fijo: alarma -25% al toque, objetivo +25% vende todo, plazo 3 meses (el plan como era al principio).
- solo_plazo: sin alarma ni objetivo, se vende al vencer los 3 meses.
- con_analisis: la alarma no vende sola; se sale solo si al cierre sigue abajo Y la tendencia sigue en contra
  (debajo de su promedio de 20 ruedas y bajando en la semana). Es una aproximación del "no salir sin análisis y ok del
  supervisor" (03/12): la historia no tiene las noticias ni los analistas de cada día, solo el precio.
- stop_pegado: alarma -8% al toque (Minervini), para comparar.
- dejar_correr: al llegar al objetivo no vende; sigue con alarma 10% debajo del máximo hasta el plazo.
- estirar_si_sube: al vencer, si está arriba de su promedio de 50 ruedas y subiendo en el mes, se estira 2 meses más
  con alarma 10% debajo del máximo (01/12, caso PAMP: "no quiere salir si hay proyección de suba").
- asegurar_mitad: vende la mitad a +10% (la regla que Clau no quiere; queda como referencia).
- reglas_de_hoy: con_analisis + dejar_correr + estirar_si_sube juntas (como trabaja la mesa desde el 03/12).

Todo con comisión de compra y venta. El resultado se guarda en `historia/reglas_salida` y los analistas lo leen como
DATO (no vota): `dato()` arma la frase para la situación del papel (cerca de la alarma, en el objetivo, al vencer).
"""
from __future__ import annotations

from datetime import date, timedelta

CLAVE = "historia/reglas_salida"
PLAZO = 63          # 3 meses de ruedas
EXTRA = 42          # 2 meses más al estirar
STOP, OBJ = 0.75, 1.25
TRAIL = 0.10

NOMBRES = {
    "plan_fijo": "plan fijo (alarma -25% al toque, objetivo +25%, 3 meses)",
    "solo_plazo": "solo el plazo (sin alarma ni objetivo)",
    "con_analisis": "la alarma no vende sola: se sale si la tendencia sigue en contra",
    "stop_pegado": "alarma pegada -8% al toque",
    "dejar_correr": "en el objetivo no vende: alarma 10% bajo el máximo",
    "estirar_si_sube": "al vencer, estirar 2 meses si sigue en suba",
    "asegurar_mitad": "vender la mitad a +10%",
    "reglas_de_hoy": "las reglas de hoy (análisis antes de salir + dejar correr + estirar)",
}
REGLAS = list(NOMBRES)
MERCADOS = {"acciones": "acciones argentinas (en dólares)", "cedears": "CEDEARs"}


def _prom(c: list[float], i: int, n: int) -> float:
    xs = c[max(0, i - n + 1):i + 1]
    return sum(xs) / len(xs)


def _sube(c: list[float], i: int) -> bool:
    """Proyección de suba con lo que se ve en el precio: arriba del promedio de 50 y el mes en positivo."""
    return i >= 50 and c[i] > _prom(c, i, 50) and c[i] > c[i - 20]


def _en_contra(c: list[float], i: int) -> bool:
    """Lo que diría el análisis con solo el precio: debajo del promedio de 20 y la semana en baja."""
    return c[i] < _prom(c, i, 20) and c[i] < c[i - 5]


def simular(v: dict, i: int, regla: str, com_pct: float = 1.2) -> dict | None:
    """Una entrada al cierre de la rueda i con una regla. v = {"c": [...], "h": [...], "l": [...], "o": [...]}.
    Devuelve {ret (en %, neto de comisión), ruedas, motivo} o None si no hay historia suficiente."""
    c, h, lo, op = v["c"], v["h"], v["l"], v.get("o") or v["c"]
    n = len(c)
    if i < 50 or i + PLAZO >= n:
        return None
    e = c[i]
    stop = e * (0.92 if regla == "stop_pegado" else STOP)
    al_toque = regla in ("plan_fijo", "stop_pegado", "dejar_correr", "estirar_si_sube", "asegurar_mitad")
    con_obj = regla in ("plan_fijo", "con_analisis", "stop_pegado", "estirar_si_sube", "asegurar_mitad")
    corre = regla in ("dejar_correr", "reglas_de_hoy")
    estira = regla in ("estirar_si_sube", "reglas_de_hoy")
    sin_stop = regla == "solo_plazo"
    fin = i + PLAZO
    mitad = None   # precio al que vendió la mitad (asegurar_mitad)
    trail, maxi = None, e
    j = i + 1
    salida, motivo, estirada = None, "plazo", False
    while j <= min(fin, n - 1):
        maxi = max(maxi, h[j])
        if trail is not None:
            nivel = maxi * (1 - TRAIL)
            if lo[j] <= nivel:
                salida, motivo = min(op[j], nivel), "alarma bajo el máximo"
                break
        elif not sin_stop:
            if al_toque and lo[j] <= stop:
                salida, motivo = min(op[j], stop), "alarma"
                break
            if not al_toque and c[j] <= stop and _en_contra(c, j):
                salida, motivo = c[j], "alarma con análisis"
                break
        if regla == "asegurar_mitad" and mitad is None and h[j] >= e * 1.10:
            mitad = max(op[j], e * 1.10)
        if h[j] >= e * OBJ and trail is None:
            if con_obj:
                salida, motivo = max(op[j], e * OBJ), "objetivo"
                break
            if corre:
                trail = True
        if j == fin and estira and fin == i + PLAZO and _sube(c, j):
            fin = min(n - 1, i + PLAZO + EXTRA)
            trail, estirada = True, True
        j += 1
    if salida is None:
        j = min(fin, n - 1)
        salida = c[j]
        motivo = "plazo"
    ret = salida / e - 1
    if mitad is not None:
        ret = 0.5 * ret + 0.5 * (mitad / e - 1)
    return {"ret": round(ret * 100 - com_pct, 3), "ruedas": max(1, min(j, n - 1) - i), "motivo": motivo, "estirada": estirada}


def _p(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))]


def resumir(rs: list[dict]) -> dict:
    if not rs:
        return {"casos": 0}
    r = [x["ret"] for x in rs]
    rd = sum(x["ruedas"] for x in rs)
    return {"casos": len(r), "promedio": round(sum(r) / len(r), 2), "mediana": round(_p(r, 0.5), 2),
            "ganadoras": round(sum(1 for x in r if x > 0) / len(r) * 100), "peor10": round(_p(r, 0.1), 1),
            "mejor10": round(_p(r, 0.9), 1), "ruedas": round(rd / len(r)),
            "por_mes": round(sum(r) / rd * 21, 2) if rd else 0.0}


def entradas(v: dict, tipo: str, paso: int = 20) -> list[int]:
    """Índices de entrada con las mismas reglas de la línea de posiciones (aprox. con el cierre)."""
    c, vol = v["c"], v.get("v") or [0] * len(v["c"])
    out, ult = [], -999
    for i in range(60, len(c) - PLAZO):
        if i - ult < paso:
            continue
        if tipo == "rebote":
            ok = c[i] / max(c[i - 59:i + 1]) - 1 <= -0.30 and c[i] / c[i - 20] - 1 <= -0.15
        elif tipo == "panico":
            vb = sum(vol[i - 60:i - 20]) / 40
            ok = vb > 0 and sum(vol[i - 19:i + 1]) / 20 / vb >= 1.5 and c[i] / c[i - 20] - 1 <= -0.10
        else:
            ok = i % paso == 0
        if ok:
            out.append(i)
            ult = i
    return out


def _arrays(velas: list[dict]) -> dict:
    return {"fecha": [x["fecha"] for x in velas], "c": [float(x["c"]) for x in velas],
            "h": [float(x.get("h") or x["c"]) for x in velas], "l": [float(x.get("l") or x["c"]) for x in velas],
            "o": [float(x.get("o") or x["c"]) for x in velas], "v": [float(x.get("v") or 0) for x in velas]}


def probar(series: dict[str, list[dict]], tipos: tuple = ("rebote", "panico", "cualquiera"), com_pct: float = 1.2,
           desde_reciente: str | None = None) -> dict:
    """{tipo: {"todas": {regla: resumen}, "recientes": {...}, "situaciones": {...}}} para un mercado.
    `desde_reciente` = fecha ISO: además resume solo las entradas desde esa fecha (los últimos meses)."""
    arr = {tk: _arrays(vs) for tk, vs in series.items() if len(vs) > 120}
    out = {}
    for tipo in tipos:
        por, rec = {r: [] for r in REGLAS}, {r: [] for r in REGLAS}
        sit = {"tocaron_alarma": [], "objetivo": [], "al_vencer_en_suba": []}
        for v in arr.values():
            for i in entradas(v, tipo):
                res = {r: simular(v, i, r, com_pct) for r in REGLAS}
                if any(x is None for x in res.values()):
                    continue
                for r, x in res.items():
                    por[r].append(x)
                    if desde_reciente and v["fecha"][i] >= desde_reciente:
                        rec[r].append(x)
                pf = res["plan_fijo"]
                if pf["motivo"] == "alarma":
                    fin = v["c"][i + PLAZO]
                    sit["tocaron_alarma"].append({"al_toque": pf["ret"], "con_analisis": res["con_analisis"]["ret"],
                                                  "arriba_al_vencer": fin > v["c"][i], "sobre_alarma": fin > v["c"][i] * STOP})
                elif pf["motivo"] == "objetivo":
                    sit["objetivo"].append({"vender": pf["ret"], "dejar_correr": res["dejar_correr"]["ret"],
                                            "hasta_plazo": res["solo_plazo"]["ret"]})
                if res["estirar_si_sube"]["estirada"]:  # seguía abierta al vencer y en suba: vender ahí o estirar
                    sit["al_vencer_en_suba"].append({"vender": pf["ret"], "estirar": res["estirar_si_sube"]["ret"]})
        ta, ob, ve = sit["tocaron_alarma"], sit["objetivo"], sit["al_vencer_en_suba"]
        prom = lambda xs, k: round(sum(x[k] for x in xs) / len(xs), 2) if xs else None
        out[tipo] = {
            "todas": {r: resumir(xs) for r, xs in por.items()},
            "recientes": {r: resumir(xs) for r, xs in rec.items()} if desde_reciente else {},
            "situaciones": {
                "tocaron_alarma": {"casos": len(ta), "arriba_al_vencer": round(sum(x["arriba_al_vencer"] for x in ta) / len(ta) * 100) if ta else None,
                                   "sobre_alarma": round(sum(x["sobre_alarma"] for x in ta) / len(ta) * 100) if ta else None,
                                   "al_toque": prom(ta, "al_toque"), "con_analisis": prom(ta, "con_analisis")},
                "objetivo": {"casos": len(ob), "vender": prom(ob, "vender"), "dejar_correr": prom(ob, "dejar_correr"),
                             "hasta_plazo": prom(ob, "hasta_plazo"),
                             "hasta_plazo_debajo": round(sum(x["hasta_plazo"] < x["vender"] for x in ob) / len(ob) * 100) if ob else None},
                "al_vencer_en_suba": {"casos": len(ve), "vender": prom(ve, "vender"), "estirar": prom(ve, "estirar")},
            },
        }
    return out


def _s(x: float | None, d: int = 1) -> str:
    if x is None:
        return "s/d"
    return ("+" if x >= 0 else "") + f"{x:.{d}f}".replace(".", ",")


def conclusiones(res: dict) -> list[str]:
    """Frases cortas por mercado (sobre 'cualquiera' y las entradas de la mesa juntas)."""
    out = []
    for m, nom in MERCADOS.items():
        r = res.get(m) or {}
        for tipo, tnom in (("cualquiera", "un día cualquiera"), ("rebote", "rebotes"), ("panico", "pánicos")):
            t = (r.get(tipo) or {}).get("todas") or {}
            base = t.get("plan_fijo") or {}
            if (base.get("casos") or 0) < 30:
                continue
            mejor = max((x for x in REGLAS if (t.get(x) or {}).get("casos")), key=lambda x: t[x]["promedio"])
            hoy_ = t.get("reglas_de_hoy") or {}
            out.append(f"{nom}, {tnom} ({base['casos']} casos): plan fijo {_s(base['promedio'])}% promedio "
                       f"(peor 10% {_s(base['peor10'], 0)}%); reglas de hoy {_s(hoy_.get('promedio'))}% "
                       f"(peor 10% {_s(hoy_.get('peor10'), 0)}%); la que más rindió: {NOMBRES[mejor]} {_s(t[mejor]['promedio'])}%.")
            s = (r.get(tipo) or {}).get("situaciones") or {}
            ta = s.get("tocaron_alarma") or {}
            if (ta.get("casos") or 0) >= 15:
                out.append(f"{nom}, {tnom}: de las que tocaron la alarma -25%, {ta['arriba_al_vencer']} de cada 100 estaban arriba "
                           f"de la compra al vencer; salir al toque {_s(ta['al_toque'])}% vs esperar el análisis {_s(ta['con_analisis'])}%.")
    return out


def armar(acciones: dict[str, list[dict]], cedears: dict[str, list[dict]], hoy: date, com_pct: float = 1.2) -> dict:
    desde = (hoy - timedelta(days=365)).isoformat()
    res = {"fecha": hoy.isoformat(), "plazo_ruedas": PLAZO, "comision_pct": com_pct,
           "acciones": probar(acciones, com_pct=com_pct, desde_reciente=desde) if acciones else {},
           "cedears": probar(cedears, com_pct=com_pct, desde_reciente=desde) if cedears else {}}
    res["conclusiones"] = conclusiones(res)
    return res


def _mercado(grupo: str | None, tk: str = "") -> str | None:
    g = (grupo or "").lower()
    if g in ("acciones", "cedears"):
        return g
    return None


def situacion(c: dict, precio: float, alarma_toco: bool = False, vence_ya: bool = False) -> str:
    """Qué parte de la prueba le sirve al papel: "alarma" (tocó la alarma o pierde 15% o más), "objetivo" (llegó al
    objetivo del plan) o "vence" (el plazo vence ya)."""
    compra = float(c.get("precio") or 0)
    obj = c.get("objetivo_idea")
    if alarma_toco or (compra and 0.2 < precio / compra and precio <= compra * 0.85):
        return "alarma"
    if obj and precio >= float(obj):
        return "objetivo"
    return "vence" if vence_ya else ""


def dato(res: dict | None, grupo: str | None, situacion: str, tipo: str = "cualquiera") -> str:
    """Frase para los analistas según la situación del papel: "alarma" (cerca o debajo de la alarma del plan),
    "objetivo" (llegó al objetivo) o "vence" (vence el plazo y sigue en suba). Es un dato, no un voto."""
    m = _mercado(grupo)
    if not res or not m:
        return ""
    s = (((res.get(m) or {}).get(tipo) or {}).get("situaciones") or {})
    nom = "acciones argentinas" if m == "acciones" else "CEDEARs"
    if situacion == "alarma":
        x = s.get("tocaron_alarma") or {}
        if (x.get("casos") or 0) < 15:
            return ""
        return (f"📜 Prueba histórica ({nom}, {x['casos']} casos): de las que tocaron la alarma -25%, {x['arriba_al_vencer']} de cada 100 "
                f"terminaron arriba de la compra al vencer; salir al toque dejó {_s(x['al_toque'])}% y esperar a que el análisis "
                f"confirme {_s(x['con_analisis'])}%.")
    if situacion == "objetivo":
        x = s.get("objetivo") or {}
        if (x.get("casos") or 0) < 15:
            return ""
        return (f"📜 Prueba histórica ({nom}, {x['casos']} casos que llegaron a +25%): vender en el objetivo dejó {_s(x['vender'])}%, "
                f"dejarla correr con alarma 10% bajo el máximo {_s(x['dejar_correr'])}%"
                + (f", y tenerla hasta el plazo sin alarma {_s(x['hasta_plazo'])}% (terminó peor que vendiendo {x['hasta_plazo_debajo']} de cada 100 veces)"
                   if x.get("hasta_plazo") is not None else "") + ".")
    if situacion == "vence":
        x = s.get("al_vencer_en_suba") or {}
        if (x.get("casos") or 0) < 15:
            return ""
        return (f"📜 Prueba histórica ({nom}, {x['casos']} casos que vencían en suba): vender al vencer dejó {_s(x['vender'])}%, "
                f"estirar 2 meses con alarma 10% bajo el máximo {_s(x['estirar'])}%.")
    return ""
