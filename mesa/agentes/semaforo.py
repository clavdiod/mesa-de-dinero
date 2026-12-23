"""Semáforo previo a la apertura (23/12/2026, pedido de Clau): cómo vienen en Nueva York, antes de que abra, los papeles
de tu cartera. Va en la revisión de las 8:15, que hasta ahora solo miraba los precios de la última ronda de ayer.

- Solo INFORMA: no vota, no cambia el mantener/vender, ni alarmas, ni propuestas de compra.
- Fuente: Yahoo (gratis). No gasta consultas de IOL ni tokens de IA.
- El cierre de referencia se saca de las velas con fecha (última vela de la rueda regular anterior), no del "cierre
  anterior" que informa Yahoo, que antes de la apertura puede ser el de otro día.
- Sin operaciones de hoy en Nueva York (feriado allá, papel sin movimiento, Yahoo caído) dice "sin dato", nunca 0%.
- Solo CEDEARs. Los ADR argentinos se probaron y quedaron afuera: con ~2 años de historia, de los avisos de 1,5% o más
  en CEDEARs líquidos el 95% abrió para ese lado; en los ADR, el 64%, y el salto típico fue apenas el 16% de lo avisado
  (a esa hora casi no operan). Ver scripts/probar_semaforo.py.
- Cada CEDEAR se gana el color con su propia historia (`confiable`): los poco operados (BAK, SID, GGB, VIST...) muestran a
  esa hora precios sueltos que no se cumplen al abrir. Esos se nombran aparte, sin color ni porcentaje.
- Sirve para saber cómo abre, no para ganar: después de abrir, el papel no siguió para el mismo lado (promedio ~0%).
- config semaforo.modo: "sombra" (se anota y se mide, no se muestra) | "visible" | "apagado".
"""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ..nucleo.config import config

NY = ZoneInfo("America/New_York")
CLAVE = "semaforo/registro"
CONTEXTO = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "USO": "petróleo", "GLD": "oro"}
# CEDEARs cuyo código en BYMA no es el de Nueva York
A_NY = {"BRKB": "BRK-B", "DISN": "DIS", "NOKA": "NOK", "XROX": "XRX"}
UMBRAL = 1.5          # % desde el que se pinta verde o rojo
DIAS_REF_MAX = 6      # un cierre de referencia más viejo que esto no sirve
MOV_MAX = 60.0        # más que esto es casi seguro un split o un dato roto
DIAS_REGISTRO = 60
HISTORIA = "730d"
CASOS_MIN = 20        # avisos pasados que hacen falta para juzgar un papel
IGUAL_MIN = 85        # % de esos avisos que abrió para el mismo lado
PARTE_MIN = 60        # % del movimiento de las 8:15 que seguía en la apertura (caso típico)


def _cfg() -> dict:
    return config().get("semaforo") or {}


def modo() -> str:
    return str(_cfg().get("modo") or "apagado")


def _p(x: float) -> str:
    return f"{'+' if x > 0 else ''}{x:.1f}%".replace(".", ",")


# ---------- velas ----------
def leer_velas(res: dict) -> tuple[list[tuple[int, float, float]], dict[str, tuple[int, int]]]:
    """De la respuesta de Yahoo: [(inicio, apertura, cierre)] y {fecha NY: (abre, cierra)} de la rueda regular.
    El horario por día importa en las medias ruedas (24/12): después de las 13 ya no es rueda regular."""
    q = res["indicators"]["quote"][0]
    velas = [(int(t), float(o or c), float(c)) for t, o, c in zip(res.get("timestamp") or [], q.get("open") or [], q.get("close") or []) if c]
    horario = {}
    tp = (res.get("meta") or {}).get("tradingPeriods")
    for grupo in (tp.get("regular") if isinstance(tp, dict) else None) or []:
        for x in grupo if isinstance(grupo, list) else [grupo]:
            horario[datetime.fromtimestamp(x["start"], NY).date().isoformat()] = (int(x["start"]), int(x["end"]))
    return velas, horario


def _regular(ts: int, horario: dict) -> bool:
    d = datetime.fromtimestamp(ts, NY)
    h = horario.get(d.date().isoformat())
    if h:
        return h[0] <= ts < h[1]
    return 9 * 60 + 30 <= d.hour * 60 + d.minute < 16 * 60


def medir(velas: list[tuple[int, float, float]], horario: dict, corte: datetime) -> dict | None:
    """Variación entre el último cierre regular ANTERIOR a hoy (fecha de Nueva York) y la última operación de hoy hasta
    `corte`. None si hoy no operó o la referencia es vieja."""
    lim, hoy = corte.timestamp(), corte.astimezone(NY).date()
    ref = ult = None
    for ts, _, c in velas:
        if ts > lim:
            break
        f = datetime.fromtimestamp(ts, NY).date()
        if f < hoy:
            if _regular(ts, horario):
                ref = (f, c)
        elif f == hoy:
            ult = (ts, c)
    if not ref or not ult or (hoy - ref[0]).days > DIAS_REF_MAX:
        return None
    var = (ult[1] / ref[1] - 1) * 100
    if abs(var) > MOV_MAX:
        return None
    return {"var": round(var, 2), "precio": ult[1], "ref": ref[1], "ref_fecha": ref[0].isoformat()}


def bajar(simbolo: str, rango: str = "10d") -> dict | None:
    """Velas de una hora con pre-market. No imprime el símbolo si falla: el log de GitHub es público."""
    from urllib.parse import quote

    from ..datos.gratis import _S, _UA_JSON
    try:
        r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(simbolo)}?range={rango}&interval=60m&includePrePost=true",
                   headers=_UA_JSON, timeout=10)
        return r.json()["chart"]["result"][0]
    except Exception:
        return None


# ---------- semáforo ----------
def simbolos(cartera: list[dict], precios: dict) -> dict[str, str]:
    """{ticker tuyo: símbolo en Nueva York}, solo CEDEARs (los ADR no pasaron la prueba)."""
    out = {}
    for c in cartera or []:
        tk = str(c.get("ticker") or "").upper()
        if not tk:
            continue
        base = tk[:-1] if tk[-1:] in ("D", "C") and tk[:-1] in precios else tk
        if (precios.get(tk) or {}).get("grupo") == "cedears" or (precios.get(base) or {}).get("grupo") == "cedears":
            out[tk] = A_NY.get(base, base.replace(".", "-"))
    return out


def color(var: float, umbral: float) -> str:
    return "🟢" if var >= umbral else "🔴" if var <= -umbral else "🟡"


def armar(cartera: list[dict], precios: dict, ahora: datetime, bajar_fn=bajar) -> dict | None:
    """{hora, papeles: {tk: {...}}, contexto, sin_dato, linea} o None si no tenés CEDEARs."""
    from concurrent.futures import ThreadPoolExecutor
    from functools import partial
    if bajar_fn is bajar:
        bajar_fn = partial(bajar, rango=HISTORIA)
    mios = simbolos(cartera, precios)
    if not mios:
        return None
    umbral = float(_cfg().get("umbral_pct") or UMBRAL)
    todos = list(dict.fromkeys([*mios.values(), *CONTEXTO]))

    def uno(s):
        try:
            res = bajar_fn(s)
            if not res:
                return None
            velas, horario = leer_velas(res)
            m = medir(velas, horario, ahora)
            if m and s not in CONTEXTO:
                hoy = ahora.astimezone(NY).date().isoformat()
                m["confiable"] = confiable([x for x in historia(velas, horario) if x["fecha"] < hoy], umbral)
            return m
        except Exception:
            return None
    with ThreadPoolExecutor(8) as ex:
        d = {s: r for s, r in zip(todos, ex.map(uno, todos)) if r}
    papeles = {tk: {"ny": s, **d[s], "color": color(d[s]["var"], umbral) if d[s].get("confiable", True) else ""} for tk, s in mios.items() if s in d}
    out = {"fecha": ahora.date().isoformat(), "hora": ahora.strftime("%H:%M"), "umbral": umbral, "papeles": papeles,
           "contexto": {s: d[s]["var"] for s in CONTEXTO if s in d}, "sin_dato": [t for t in mios if t not in papeles]}
    out["linea"] = linea(out)
    return out


def linea(s: dict) -> str:
    if not s["papeles"] and not s["contexto"]:
        return "🌙 Antes de abrir: sin dato de Nueva York (feriado allá o no respondió la fuente)."
    mov = sorted((x for x in s["papeles"].items() if x[1]["color"] in ("🟢", "🔴")), key=lambda x: -abs(x[1]["var"]))
    quietos = sum(1 for x in s["papeles"].values() if x["color"] == "🟡")
    flojos = [tk for tk, x in s["papeles"].items() if not x["color"]]
    partes = [f"{x['color']} {tk} {_p(x['var'])}" for tk, x in mov]
    if quietos:
        partes.append(f"🟡 {'el resto' if mov else 'tus papeles'} sin cambios grandes ({quietos})")
    txt = "🌙 Tus CEDEARs antes de abrir, en Nueva York: " + " · ".join(partes) + "." if partes else "🌙 Antes de abrir, en Nueva York:"
    if s["contexto"]:
        txt += " " + ", ".join(f"{CONTEXTO[k]} {_p(v)}" for k, v in s["contexto"].items()) + "."
    if flojos:
        txt += " Sin precio confiable a esta hora: " + ", ".join(flojos) + "."
    if s["sin_dato"]:
        txt += " Sin dato: " + ", ".join(s["sin_dato"]) + "."
    return txt + " Hay poco volumen a esta hora: puede cambiar. Solo informa."


def mostrar(inf: dict, s: dict | None) -> dict:
    """Pone el renglón arriba de todo. No toca ninguna otra línea ni el resumen corto del aviso."""
    if not s:
        return inf
    return {**inf, "lineas": [s["linea"]] + inf["lineas"], "texto": (s["linea"] + " " + inf["texto"])[:6000]}


# ---------- medición propia ----------
def anotar(registro: list | None, s: dict) -> list:
    """Un día por fila; si se repite el día, vale la última lectura."""
    fila = {"fecha": s["fecha"], "hora": s["hora"], "sin_dato": len(s["sin_dato"]),
            "papeles": {x["ny"]: {"var": x["var"], "ref_fecha": x["ref_fecha"], "confiable": x.get("confiable", True)} for x in s["papeles"].values()}}
    return ([x for x in registro or [] if x["fecha"] != s["fecha"]] + [fila])[-DIAS_REGISTRO:]


def dia_real(velas: list, horario: dict, fecha: str) -> dict | None:
    """Qué hizo de verdad Nueva York ese día contra el cierre anterior: {apertura, cierre} en %."""
    ref = ap = ci = None
    for ts, o, c in velas:
        f = datetime.fromtimestamp(ts, NY).date().isoformat()
        if f > fecha:
            break
        if not _regular(ts, horario):
            continue
        if f < fecha:
            ref = c
        else:
            ap = ap or o
            ci = c
    if not (ref and ap and ci):
        return None
    return {"apertura": round((ap / ref - 1) * 100, 2), "cierre": round((ci / ref - 1) * 100, 2)}


def historia(velas: list, horario: dict) -> list[dict]:
    """[{fecha, var, apertura, cierre}] de cada día: lo que se veía a las 8:15 y lo que pasó. Solo velas de una hora ya
    terminadas a las 8:15 (empezaron 7:15 o antes), para no mirar el futuro."""
    from ..nucleo.reloj import TZ
    por_dia: dict[str, list] = {}
    for v in velas:
        por_dia.setdefault(datetime.fromtimestamp(v[0], NY).date().isoformat(), []).append(v)
    dias, out = sorted(por_dia), []
    for i in range(1, len(dias)):
        cerca = [v for d in dias[max(0, i - 2): i + 1] for v in por_dia[d]]
        m = medir(cerca, horario, datetime.fromisoformat(dias[i] + "T07:15:00").replace(tzinfo=TZ))
        r = dia_real(cerca, horario, dias[i])
        if m and r and abs(r["apertura"]) < MOV_MAX:
            out.append({"fecha": dias[i], "var": m["var"], **r})
    return out


def confiable(filas: list[dict], umbral: float) -> bool:
    """¿Los avisos pasados de este papel se cumplieron al abrir? Con pocos avisos (papeles tranquilos) mira movimientos más
    chicos; si ni así alcanza, no se lo da por bueno."""
    for u in (umbral, umbral / 2):
        r = resumen(filas, u)
        if r["n"] >= CASOS_MIN:
            return r["apertura_igual"] >= IGUAL_MIN and r["parte_mediana"] >= PARTE_MIN
    return False


def completar(registro: list, hoy: str, bajar_fn=bajar) -> list:
    """Agrega a las filas de los últimos días lo que pasó después (apertura y cierre de Nueva York)."""
    desde = (datetime.fromisoformat(hoy) - timedelta(days=8)).date().isoformat()
    faltan = [(f, tk) for f in registro if desde <= f["fecha"] < hoy for tk, x in f["papeles"].items() if "cierre" not in x]
    velas = {}
    for tk in {tk for _, tk in faltan}:
        res = bajar_fn(tk)
        if res:
            velas[tk] = leer_velas(res)
    for f, tk in faltan:
        r = dia_real(*velas[tk], f["fecha"]) if tk in velas else None
        if r:
            f["papeles"][tk].update(r)
    return registro


def resumen(filas: list[dict], umbral: float) -> dict:
    """filas: [{var, apertura, cierre, fecha}]. De las señales verdes y rojas: cuántas siguieron para el mismo lado."""
    f = [x for x in filas if abs(x["var"]) >= umbral and x.get("cierre") is not None]
    if not f:
        return {"n": 0}
    sg = lambda x: 1 if x["var"] > 0 else -1
    n = len(f)
    parte = sorted(x["apertura"] / x["var"] for x in f)
    sigue = [((1 + x["cierre"] / 100) / (1 + x["apertura"] / 100) - 1) * 100 * sg(x) for x in f]
    return {"n": n, "dias": len({x["fecha"] for x in f}),
            "apertura_igual": round(sum(x["apertura"] * sg(x) > 0 for x in f) / n * 100),
            "apertura_mitad": round(sum(p >= 0.5 for p in parte) / n * 100),
            "parte_mediana": round(parte[n // 2] * 100),
            "cierre_igual": round(sum(x["cierre"] * sg(x) > 0 for x in f) / n * 100),
            "despues_de_abrir": round(sum(sigue) / n, 2)}


def correr(a, cartera: list, estado: dict, ahora: datetime, inf: dict, guardar: bool = True) -> dict:
    """Lo que llama la revisión de la mañana. Cualquier falla deja el informe como estaba."""
    m = modo()
    if m not in ("sombra", "visible"):
        return inf
    try:
        s = armar(cartera, estado.get("precios") or {}, ahora)
        if not s:
            return inf
        print(f"[semáforo] {m}: {len(s['papeles'])} con dato, {len(s['sin_dato'])} sin dato")
        if m == "visible":
            inf = mostrar(inf, s)
    except Exception as ex:
        print(f"[semáforo] {type(ex).__name__}")
        return inf
    if guardar:
        try:
            a.put(CLAVE, completar(anotar(a.get(CLAVE), s), s["fecha"]))
        except Exception as ex:
            print(f"[semáforo] registro: {type(ex).__name__}")
    return inf
