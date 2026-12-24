"""Fundamentos de los CEDEARs (04/11): P/E, crecimiento de ganancias, PEG, flujo de caja libre y si es cíclica.

Fuente gratis: las ganancias que cada empresa publica en la SEC de EE.UU. (companyfacts) y el precio de Yahoo.
Es SOLO un dato para leer, sin voto: en 10 años de historia (53 empresas, 4.085 meses) lo barato no rindió más
ni lo caro menos a 3 meses (ver Aprendizajes 04/11). La base de la SEC se refresca una vez por semana por empresa.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, pstdev

from ..datos.gratis import _S, yahoo_varios

H = {"User-Agent": "MesaDeDinero research bot (uso personal, sin fines comerciales)", "Accept": "application/json"}
CLAVE = "fundamentos/cedears"
NO_EMPRESA = {"SPY", "QQQ", "DIA", "IWM", "GLD", "SLV", "EWZ", "XLE", "ARKK", "IBB", "BITO", "IBIT", "ETHA", "EEM", "XLF", "SMH", "URA"}


# 23/12: empresas que cambiaron de número en la SEC. El nuevo arranca vacío y la historia queda en el anterior: {nuevo: [anteriores]}
NUMERO_ANTERIOR = {"0002115436": ["0000034088"]}  # Exxon Mobil (XOM)


def _ciks() -> dict[str, str]:
    j = _S.get("https://www.sec.gov/files/company_tickers.json", headers=H, timeout=30).json()
    return {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in j.values()}


def hechos(cik: str) -> dict:
    """El archivo de balances de la SEC (companyfacts). Si la empresa cambió de número, le suma lo publicado con el anterior."""
    baja = lambda c: _S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json", headers=H, timeout=40).json()
    j = baja(cik)
    for viejo in NUMERO_ANTERIOR.get(cik, []):
        for tax, conceptos in (baja(viejo).get("facts") or {}).items():
            for k, d in conceptos.items():
                destino = j.setdefault("facts", {}).setdefault(tax, {}).setdefault(k, {}).setdefault("units", {})
                for un, xs in (d.get("units") or {}).items():
                    destino[un] = xs + destino.get(un, [])
    return j


def _periodos(unidades: list[dict], dmin: int, dmax: int) -> list[tuple[str, float]]:
    """(fin, valor) de los períodos de esa duración, la primera vez que se publicó cada uno."""
    q: dict[str, tuple[str, float]] = {}
    for x in unidades or []:
        if not (x.get("start") and x.get("end") and x.get("filed")):
            continue
        d = (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days
        if dmin <= d <= dmax:
            q[x["end"]] = min(q.get(x["end"], (x["filed"], x["val"])), (x["filed"], x["val"]))
    return sorted((e, v) for e, (_, v) in q.items())


def base_sec(cik: str) -> dict | None:
    """Lo que no cambia con el precio: ganancias 12m, crecimiento, si es cíclica, flujo de caja libre por acción."""
    j = hechos(cik)
    from . import afuera as _af  # 23/12: las de afuera publican una vez por año, con otros nombres y en su moneda
    g = j.get("facts", {}).get("us-gaap", {})
    u = lambda k, un="USD": ((g.get(k) or {}).get("units") or {}).get(un) or []
    eps = _periodos(u("EarningsPerShareDiluted", "USD/shares") or u("EarningsPerShareBasic", "USD/shares"), 80, 100)
    otra = lambda: {"afuera": e} if (e := _af.evaluar(j)) else None
    if len(eps) < 8:
        return otra()
    v = [x for _, x in eps]
    from .ganancia12m import calcular  # 23/12: antes sumaba 4 trimestres sueltos y se salteaba el cuarto del año
    g12 = calcular(g)
    if not g12:
        return otra()
    ult5 = v[-20:]
    out = {"eps_12m": g12["eps"], "al": g12["al"], "pub": g12["pub"], "crec": g12["crec"],
           "ciclica": bool(pstdev(ult5) / (abs(mean(ult5)) + 1e-9) > 0.8)}
    ocf = _periodos(u("NetCashProvidedByUsedInOperatingActivities"), 350, 380)
    capex = dict(_periodos(u("PaymentsToAcquirePropertyPlantAndEquipment"), 350, 380))
    acc = ((j.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}).get("units") or {}).get("shares") or []
    acciones = max(acc, key=lambda x: x.get("end", ""))["val"] if acc else None
    if ocf and acciones:
        fin, o = ocf[-1]
        out["fcf_accion"] = round((o - capex.get(fin, 0)) / acciones, 4)
    try:  # 23/12: chequeo de trampa (solo informa), con los mismos datos ya bajados
        from . import trampa as _tr
        tr = _tr.evaluar(j)
        if tr:
            out["trampa"] = {k: tr.get(k) for k in ("al", "senales", "medidas", "veces", "ventas_pct")}
    except Exception as ex:
        print(f"[trampa] {ex}")
    try:  # 24/12: crecimiento exigido por el precio (solo informa), con los mismos datos ya bajados
        from . import exigido as _ex
        cb = _ex.base(g, g12["al"])
        out["caja_12m"] = cb.pop("caja_accion", None)
        out["crec_base"] = cb
    except Exception as ex:
        print(f"[exigido] {ex}")
    return out


def desdoblamientos(t: str) -> list[tuple[str, float]]:
    """[(fecha, acciones nuevas por cada vieja)] de los últimos 2 años (Yahoo, gratis)."""
    from datetime import datetime, timezone
    from ..datos.gratis import _UA_JSON
    r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?range=2y&interval=1mo&events=split", headers=_UA_JSON, timeout=30)
    sp = ((r.json()["chart"]["result"][0].get("events") or {}).get("splits") or {}).values()
    return sorted((datetime.fromtimestamp(s["date"], timezone.utc).date().isoformat(), s["numerator"] / s["denominator"])
                  for s in sp if s.get("numerator") and s.get("denominator"))


def ajustar_desdoblamiento(f: dict, splits: list[tuple[str, float]]) -> bool:
    """Si la acción se desdobló DESPUÉS del último balance, lleva los datos por acción a las acciones de hoy (SNDK, 8 a 1 el 20/11)."""
    desde = max(f.get("pub") or f.get("al") or "9999", f.get("split_al") or "")
    k = 1.0
    for d, r in splits:
        if d > desde:
            k *= r
            f["split_al"] = d
    if k == 1.0:
        return False
    for c in ("eps_12m", "fcf_accion", "caja_12m"):
        if f.get(c) is not None:
            f[c] = round(f[c] / k, 4)
    return True


def actualizar(a, universo: list[str], hoy: date, maximo: int = 40) -> dict:
    """Refresca la base de la SEC (semanal, hasta `maximo` empresas por día) y recalcula P/E y PEG con el precio de hoy."""
    from concurrent.futures import ThreadPoolExecutor
    tabla = a.get(CLAVE) or {}
    emp = [t for t in universo if t not in NO_EMPRESA]
    viejo = (hoy - timedelta(days=7)).isoformat()
    vieja_cuenta = lambda f: f.get("eps_12m") is not None and "pub" not in f  # 23/12: guardadas con la suma equivocada
    pend = [t for t in emp if (tabla.get(t) or {}).get("sec_fecha", "") < viejo or vieja_cuenta(tabla[t])]
    pend = sorted(pend, key=lambda t: not vieja_cuenta(tabla.get(t) or {}))[:maximo]
    if pend:
        try:
            cik = _ciks()
        except Exception as ex:
            print(f"[fundamentos] SEC: {ex}")
            cik, pend = {}, []  # 23/12: sin el listado no se toca nada (antes quedaban todas "sin datos" una semana)

        def uno(t):
            c = cik.get(t.replace(".", "-"))
            try:
                return t, (base_sec(c) if c else None)
            except Exception as ex:
                print(f"[fundamentos] {t}: {ex}")
                return t, False

        with ThreadPoolExecutor(4) as ex:  # la SEC pide no pasar de 10 consultas por segundo
            for t, b in ex.map(uno, pend):
                if b is False:
                    continue  # error de red: se reintenta otro día
                previo = tabla.get(t) or {}
                if not b:  # 23/12 (XOM): si antes había balances y ahora no, que se vea
                    perdio = previo.get("se_perdio") or (hoy.isoformat() if previo.get("eps_12m") is not None or previo.get("afuera") else None)
                    b = {"sin_datos": True, **({"se_perdio": perdio} if perdio else {})}
                    if perdio:
                        print(f"[fundamentos] OJO {t}: antes tenía balances en la SEC y ahora no (¿cambió de número?)")
                tabla[t] = {**b, "sec_fecha": hoy.isoformat()}
    precios = yahoo_varios([t for t in emp if (tabla.get(t) or {}).get("eps_12m")])
    def raro(t):  # recién bajado de la SEC, o el P/E pegó un salto que no es del precio: ¿hubo desdoblamiento?
        f = tabla[t]; ayer, hoy_ = f.get("pe"), precios[t]["precio"] / f["eps_12m"]
        return t in pend or (ayer and hoy_ > 0 and not 0.67 < hoy_ / ayer < 1.5)

    def ver(t):
        try:
            ajustar_desdoblamiento(tabla[t], desdoblamientos(t))
        except Exception as ex:
            print(f"[fundamentos] desdoblamiento {t}: {ex}")

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(ver, [t for t in precios if raro(t)]))
    for t, p in precios.items():
        f = tabla[t]
        pr = p["precio"]
        f["precio_usd"] = round(pr, 2)
        f["pe"] = round(pr / f["eps_12m"], 1) if f["eps_12m"] > 0 else None
        f["peg"] = round(f["pe"] / (f["crec"] * 100), 2) if f.get("pe") and (f.get("crec") or 0) > 0 else None
        f["fcf_rinde"] = round(f["fcf_accion"] / pr * 100, 1) if f.get("fcf_accion") is not None and pr else None
        try:
            from .exigido import evaluar as _exi
            f["exigido"] = _exi(f, pr)
        except Exception as ex:
            print(f"[exigido] {t}: {ex}")
        f["fecha"] = hoy.isoformat()
    a.put(CLAVE, tabla)
    print(f"[fundamentos] {len(pend)} refrescadas en la SEC, {len(precios)} con P/E de hoy")
    return tabla


def de(a, ticker: str) -> dict | None:
    """Fundamentos guardados de un CEDEAR (acepta el símbolo con D o C al final)."""
    tabla = a.get(CLAVE) or {}
    t = ticker.upper()
    f = tabla.get(t) or (tabla.get(t[:-1]) if t[-1:] in ("D", "C") else None)
    if not (f and (f.get("eps_12m") is not None or f.get("afuera") or f.get("se_perdio"))):
        return None
    try:  # 20/11: lo que diría Graham (el Bibliotecario) va junto con los fundamentos
        from .biblioteca import de as _g
        g = _g(a, t)
        return {**f, "graham": g} if g else f
    except Exception:
        return f


def frase(f: dict | None) -> str:
    if not f:
        return ""
    if f.get("afuera"):
        from .afuera import frase as _fa
        return _fa(f["afuera"])
    if f.get("se_perdio"):
        return "⚠️ Fundamentos: la mesa dejó de encontrar sus balances en la SEC (antes los tenía). Falta el dato; no quiere decir que esté mal."
    c = lambda x: str(x).replace(".", ",")
    p = []
    if f.get("pe"):
        p.append(f"P/E {c(f['pe'])} (precio sobre ganancias de 12 meses)")
    elif (f.get("eps_12m") or 0) <= 0:
        p.append("da pérdida en los últimos 12 meses")
    if f.get("crec") is not None:
        p.append(f"ganancias {'+' if f['crec'] >= 0 else ''}{c(round(f['crec'] * 100))}% en un año")
    if f.get("peg"):
        p.append(f"PEG {c(f['peg'])}" + (" (barata para lo que crece)" if f["peg"] < 1 else " (cara para lo que crece)" if f["peg"] >= 2 else ""))
    if f.get("fcf_rinde") is not None:
        p.append(f"flujo de caja libre {'positivo' if f['fcf_rinde'] > 0 else 'negativo'} ({c(f['fcf_rinde'])}% del precio)")
    if f.get("ciclica"):
        p.append("ganancias muy variables (cíclica: el P/E bajo puede ser el pico)")
    if not p:
        return ""
    return "Fundamentos (dato, sin voto): " + "; ".join(p) + ". En 10 años esto no separó ganadoras de perdedoras."
