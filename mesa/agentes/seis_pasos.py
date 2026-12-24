"""Los 6 pasos de las tasas (23/12/2026, pedido de Clau): cómo viene el mundo de los bonos, siempre en el mismo orden.
Sale de una guía de bonos que pasó Clau (5 pasos para EE.UU.); el sexto, el riesgo país, es el que falta para Argentina.

1. Fed contra el bono a 2 años: si el mercado espera subas o bajas.
2. Forma de la curva: 3 meses y 2 años contra 10 años.
3. Qué movió el 10 años en el mes: la tasa real o la inflación esperada.
4. Prima por plazo: si los bonos largos suben sin que suba el de 2 años.
5. Crédito: si a las empresas les piden más o menos que al Tesoro. Se mide con fondos (HYG contra IEI, LQD contra IEF).
6. Riesgo país: cuánto se movió, qué se gana si sigue bajando y qué se pierde si vuelve al máximo reciente.

- Solo INFORMA: no vota, no propone compras ni ventas. Los umbrales son de lectura, NO están probados con la historia.
- Gratis: Tesoro de EE.UU. (curvas), Fed de Nueva York (tasa), Yahoo (fondos), argentinadatos (riesgo país). No gasta IOL ni IA.
- FRED, la fuente de la guía, no contesta desde GitHub Actions (probado el 23/12): por eso el crédito va por fondos y no por el spread.
- Corre una vez por día, en el cierre. Lo que falta se dice "sin dato"; nunca se completa con un número inventado.
- Cada paso lleva la fecha de su dato."""
from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")

FED_NY = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/10.json"
FONDOS = ("HYG", "IEI", "LQD", "IEF")
TESORO = {"daily_treasury_yield_curve": {"3 Mo": "m3", "2 Yr": "a2", "10 Yr": "a10", "30 Yr": "a30"},
          "daily_treasury_real_yield_curve": {"10 YR": "real10"}}
MES = 20              # ruedas
VIEJO_DIAS = 10       # un dato con más días que esto no se usa
FED_DIF = 0.25        # puntos entre el 2 años y la Fed para decir que espera subas o bajas (una movida de la Fed)
PLANA = 0.10
MOVIO = 0.10          # puntos en el mes para decir que el 10 años se movió
HY_MUEVE = 1.0        # % en el mes de HYG contra IEI: con ~3 años de duración, cerca de 0,30 puntos de spread
IG_MUEVE = 0.8        # % en el mes de LQD contra IEF: con ~8 años de duración, cerca de 0,10 puntos
RP_MUEVE = 30         # igual que el Economista
DURACION = 5          # bono de ejemplo para traducir riesgo país a precio


# ---------- datos ----------
def leer_fed(d: dict) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {"fed_piso": {}, "fed_techo": {}}
    for x in d.get("refRates") or []:
        if x.get("targetRateFrom") is not None and x.get("targetRateTo") is not None:
            out["fed_piso"][x["effectiveDate"]] = float(x["targetRateFrom"])
            out["fed_techo"][x["effectiveDate"]] = float(x["targetRateTo"])
    return out


def leer_tesoro(texto: str, columnas: dict[str, str]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for f in csv.DictReader(io.StringIO(texto)):
        try:
            m, d, a = f["Date"].split("/")
            dia = date(int(a), int(m), int(d)).isoformat()
        except (KeyError, ValueError):
            continue
        for col, k in columnas.items():
            try:
                out.setdefault(k, {})[dia] = float(f[col])
            except (KeyError, TypeError, ValueError):
                continue
    return out


def _texto(url: str) -> str:
    from ..datos.gratis import _S, _UA
    r = _S.get(url, timeout=20, headers=_UA)
    r.raise_for_status()
    return r.text


def _fondo(simbolo: str) -> dict[str, float]:
    """Cierres AJUSTADOS por dividendos: estos fondos pagan todos los meses y sin ajustar parecería que caen."""
    from ..datos.gratis import _S, _UA_JSON
    r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}?range=3mo&interval=1d", headers=_UA_JSON, timeout=20)
    r.raise_for_status()
    x = r.json()["chart"]["result"][0]
    return {datetime.fromtimestamp(t, NY).date().isoformat(): float(c)
            for t, c in zip(x["timestamp"], x["indicators"]["adjclose"][0]["adjclose"]) if c}


def bajar(hoy: date, texto_fn=_texto, fondo_fn=_fondo) -> dict[str, dict[str, float]]:
    s: dict[str, dict[str, float]] = {}
    for tipo, cols in TESORO.items():
        for anio in sorted({(hoy - timedelta(days=45)).year, hoy.year}):
            try:
                url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                       f"{anio}/all?type={tipo}&field_tdr_date_value={anio}&page&_format=csv")
                for k, v in leer_tesoro(texto_fn(url), cols).items():
                    s[k] = {**(s.get(k) or {}), **v}
            except Exception as ex:
                print(f"[6 pasos] Tesoro {anio}: {type(ex).__name__}")
    try:
        s.update(leer_fed(json.loads(texto_fn(FED_NY))))
    except Exception as ex:
        print(f"[6 pasos] Fed: {type(ex).__name__}")
    for f in FONDOS:
        try:
            s[f] = fondo_fn(f)
        except Exception as ex:
            print(f"[6 pasos] {f}: {type(ex).__name__}")
    return s


# ---------- cuentas ----------
def _ult(serie: dict | None, hoy: date) -> tuple[str, float] | None:
    fs = [f for f in serie or {} if f <= hoy.isoformat()]
    if not fs or (hoy - date.fromisoformat(max(fs))).days > VIEJO_DIAS:
        return None
    return max(fs), serie[max(fs)]


def _cambio(serie: dict | None, hoy: date, ruedas: int = MES) -> float | None:
    """Último dato menos el de `ruedas` antes. None si no hay tanta historia o el último es viejo."""
    fs = sorted(f for f in serie or {} if f <= hoy.isoformat())
    if len(fs) <= ruedas or not _ult(serie, hoy):
        return None
    return serie[fs[-1]] - serie[fs[-1 - ruedas]]


def _resta(a: dict | None, b: dict | None) -> dict[str, float]:
    return {f: a[f] - b[f] for f in set(a or {}) & set(b or {})}


def _n(x: float, d: int = 2, signo: bool = False) -> str:
    x = round(x, d) + 0.0
    return f"{x:{'+' if signo else ''}.{d}f}".replace(".", ",")


def _p(n: int, nombre: str, color: str, titulo: str, texto: str, fecha: str | None) -> dict:
    return {"n": n, "nombre": nombre, "color": color, "titulo": titulo, "texto": texto, "fecha": fecha}


def _sin(n: int, nombre: str) -> dict:
    return _p(n, nombre, "", "sin dato", "La fuente no respondió o el dato es viejo.", None)


def paso_fed(s, hoy):
    piso, techo, a2 = _ult(s.get("fed_piso"), hoy), _ult(s.get("fed_techo"), hoy), _ult(s.get("a2"), hoy)
    if not (piso and techo and a2):
        return _sin(1, "La Fed")
    dif = round(a2[1] - (piso[1] + techo[1]) / 2, 3)
    t = (f"La Fed está en {_n(piso[1])}% a {_n(techo[1])}% y el bono a 2 años rinde {_n(a2[1])}% "
         f"({_n(dif, signo=True)} contra el medio del rango). ")
    if dif >= FED_DIF:
        return _p(1, "La Fed", "rojo", "el mercado espera subas", t + "Tasa más alta afuera es viento en contra para los bonos.", a2[0])
    if dif <= -FED_DIF:
        return _p(1, "La Fed", "verde", "el mercado espera bajas", t + "Tasa más baja afuera ayuda a los bonos.", a2[0])
    return _p(1, "La Fed", "amar", "no se esperan grandes cambios", t.strip(), a2[0])


def paso_curva(s, hoy):
    d2, d3 = _ult(_resta(s.get("a10"), s.get("a2")), hoy), _ult(_resta(s.get("a10"), s.get("m3")), hoy)
    if not (d2 and d3):
        return _sin(2, "La curva")
    t = f"El 10 años rinde {_n(d2[1], signo=True)} contra el de 2 años y {_n(d3[1], signo=True)} contra la letra a 3 meses. "
    peor = round(min(d2[1], d3[1]), 3)
    if peor < 0:
        return _p(2, "La curva", "rojo", "invertida", t + "El mercado apuesta a tasas más bajas más adelante: es una alerta, no una fecha.", d2[0])
    if peor < PLANA:
        return _p(2, "La curva", "amar", "casi plana", t + "Está cerca de invertirse.", d2[0])
    return _p(2, "La curva", "verde", "normal", t + "Más plazo, más tasa.", d2[0])


def paso_motor(s, hoy):
    impl = _resta(s.get("a10"), s.get("real10"))
    comun = {f: s["a10"][f] for f in impl}
    u, d, di = _ult(comun, hoy), _cambio(comun, hoy), _cambio(impl, hoy)
    if not u or d is None or di is None:
        return _sin(3, "Qué movió el 10 años")
    dr = d - di
    t = (f"Rinde {_n(u[1])}%: {_n(u[1] - impl[u[0]])} de tasa real y {_n(impl[u[0]])} de inflación esperada. "
         f"En un mes {_n(d, signo=True)} (real {_n(dr, signo=True)}, inflación {_n(di, signo=True)}). ")
    if abs(round(d, 3)) < MOVIO:
        return _p(3, "Qué movió el 10 años", "amar", "casi no se movió", t.strip(), u[0])
    motor = "la tasa real" if abs(dr) >= abs(di) else "la inflación esperada"
    if d > 0:
        cola = ("Suele pegarles a las acciones de crecimiento y a los emergentes." if motor == "la tasa real"
                else "El mercado espera más inflación o pide más por ese riesgo.")
        return _p(3, "Qué movió el 10 años", "rojo", f"subió por {motor}", t + cola, u[0])
    return _p(3, "Qué movió el 10 años", "verde", f"bajó por {motor}", t + "Alivio para los bonos largos.", u[0])


def paso_prima(s, hoy):
    d2, d10, d30 = (_cambio(s.get(k), hoy) for k in ("a2", "a10", "a30"))
    u = _ult(s.get("a30"), hoy)
    if None in (d2, d10, d30) or not u:
        return _sin(4, "Prima por plazo")
    t = f"En un mes: 2 años {_n(d2, signo=True)}, 10 años {_n(d10, signo=True)}, 30 años {_n(d30, signo=True)}. "
    largo = round(min(d10, d30) - max(d2, 0), 3)
    if largo >= MOVIO:
        return _p(4, "Prima por plazo", "rojo", "piden más por el largo plazo", t + "Los largos suben más que el de 2 años: no es la Fed, es miedo a inflación, déficit o deuda.", u[0])
    if round(max(d10, d30) - min(d2, 0), 3) <= -MOVIO:
        return _p(4, "Prima por plazo", "verde", "piden menos por el largo plazo", t + "Los largos bajan más que el de 2 años.", u[0])
    return _p(4, "Prima por plazo", "amar", "sin cambios grandes", t.strip(), u[0])


def _contra(a: dict | None, b: dict | None, hoy) -> tuple[str, float] | None:
    """Cuánto rindió `a` más que `b` en el mes, en %."""
    c = {f: a[f] / b[f] for f in set(a or {}) & set(b or {})}
    u, d = _ult(c, hoy), _cambio(c, hoy)
    return (u[0], d / (u[1] - d) * 100) if u and d is not None else None


def paso_credito(s, hoy):
    hy, ig = _contra(s.get("HYG"), s.get("IEI"), hoy), _contra(s.get("LQD"), s.get("IEF"), hoy)
    if not (hy and ig):
        return _sin(5, "El crédito")
    t = (f"En un mes, los bonos de empresas riesgosas rindieron {_n(hy[1], 1, True)}% contra los del Tesoro "
         f"y los de empresas sólidas {_n(ig[1], 1, True)}%. ")
    if hy[1] <= -HY_MUEVE or ig[1] <= -IG_MUEVE:
        return _p(5, "El crédito", "rojo", "se pone más caro", t + "El mercado pide más por el riesgo de no cobrar: suele pegarle también a Argentina.", hy[0])
    if hy[1] >= HY_MUEVE:
        return _p(5, "El crédito", "verde", "se abarata", t + "Hay más apetito por riesgo.", hy[0])
    return _p(5, "El crédito", "amar", "estable", t.strip(), hy[0])


def paso_riesgo_pais(rp: dict | None, hoy):
    u, d = _ult(rp, hoy), _cambio(rp, hoy)
    if not u or d is None:
        return _sin(6, "Riesgo país")
    desde = (hoy - timedelta(days=90)).isoformat()
    tope = max(v for f, v in rp.items() if desde <= f <= hoy.isoformat())
    # precio de un bono de esa duración modificada, sin tocar la tasa de EE.UU. (aproximado, sin convexidad)
    t = (f"{u[1]:.0f} puntos ({d:+.0f} en un mes). Un bono con duración {DURACION} gana cerca de {DURACION}% si baja 100 puntos"
         + (f" y pierde cerca de {_n((tope - u[1]) / 100 * DURACION, 0)}% si vuelve al máximo de 3 meses ({tope:.0f})." if tope - u[1] >= 20
            else f" y pierde otro tanto si sube 100. Está en el máximo de 3 meses o muy cerca."))
    if d <= -RP_MUEVE:
        return _p(6, "Riesgo país", "verde", "en baja", t, u[0])
    if d >= RP_MUEVE:
        return _p(6, "Riesgo país", "rojo", "en alza", t, u[0])
    return _p(6, "Riesgo país", "amar", "estable", t, u[0])


def resumen(pasos: list[dict]) -> str:
    c = lambda x: sum(p["color"] == x for p in pasos)
    con = 6 - c("")
    if not con:
        return "Sin datos hoy."
    t = f"{c('verde')} a favor, {c('rojo')} en contra, {c('amar')} neutros" + (f", {c('')} sin dato" if c("") else "") + "."
    afuera = sum({"verde": 1, "rojo": -1}.get(p["color"], 0) for p in pasos[:5])
    rp = pasos[5]["color"]
    if rp == "verde" and afuera < 0:
        t += " Los bonos argentinos dependen de que siga bajando el riesgo país: afuera no ayudan."
    elif rp == "rojo" and afuera > 0:
        t += " Afuera ayudan, pero el problema es local: sube el riesgo país."
    elif rp == "rojo" and afuera < 0:
        t += " En contra afuera y acá: momento de cuidado con los bonos largos."
    elif rp == "verde" and afuera > 0:
        t += " A favor afuera y acá."
    return t


def armar(hoy: date, series: dict, riesgo_pais: dict | None) -> dict:
    pasos = []
    for n, nombre, fn in ((1, "La Fed", paso_fed), (2, "La curva", paso_curva), (3, "Qué movió el 10 años", paso_motor),
                          (4, "Prima por plazo", paso_prima), (5, "El crédito", paso_credito)):
        try:
            pasos.append(fn(series, hoy))
        except Exception as ex:
            print(f"[6 pasos] paso {n}: {type(ex).__name__}")
            pasos.append(_sin(n, nombre))
    try:
        pasos.append(paso_riesgo_pais(riesgo_pais, hoy))
    except Exception as ex:
        print(f"[6 pasos] paso 6: {type(ex).__name__}")
        pasos.append(_sin(6, "Riesgo país"))
    return {"fecha": hoy.isoformat(), "resumen": resumen(pasos), "pasos": pasos}


def correr(hoy: date) -> dict:
    from ..datos import gratis
    rp = {}
    try:
        rp = dict(gratis.series_macro(1).get("riesgo_pais") or {})
        r = gratis.riesgo_pais()  # el último, si la serie viene atrasada
        if r.get("valor") and r.get("fecha"):
            rp[str(r["fecha"])[:10]] = float(r["valor"])
    except Exception as ex:
        print(f"[6 pasos] riesgo país: {type(ex).__name__}")
    return armar(hoy, bajar(hoy), rp)
