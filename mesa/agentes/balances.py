"""Analista de balances (01/12, pedido de Clau: "otro analista de balances que analice el informe de resultados").

Mira el ÚLTIMO informe de resultados (balance trimestral) de cada papel que tenés o seguís:
- Ganancia por acción contra lo que esperaban los analistas (consenso). Fuente: Nasdaq (gratis), últimos 4 balances.
- Ventas y ganancia contra el mismo trimestre del año anterior (si no hay, contra el trimestre anterior), y los
  márgenes (cuánto de cada peso vendido queda como ganancia). Fuente: Yahoo; si falla, Nasdaq.

Acciones argentinas: se usa el ADR de Nueva York (YPFD → YPF, PAMP → PAM...). Las que no tienen ADR (BYMA, COME,
METR...) no tienen consenso de analistas gratis: se dice que no hay datos.

Es una lectura, no una orden: un balance malo y recién salido es un hecho relevante de la empresa (se mira), pero no
vende solo. Las posiciones a meses siguen vendiéndose solo por alarma, objetivo, plazo o hecho relevante.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta

from .adr import ADRS

CLAVE = "balances/ultimo"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept": "application/json, text/plain, */*"}
NO_EMPRESA = {"SPY", "QQQ", "DIA", "IWM", "GLD", "SLV", "EWZ", "XLE", "ARKK", "IBB", "BITO", "IBIT", "ETHA", "EEM", "XLF", "SMH", "URA"}
REFRESCO_DIAS = 3


def simbolo(tk: str) -> str | None:
    """Símbolo en Nueva York: ADR para las acciones locales, el mismo para los CEDEARs (sin la D o C del dólar)."""
    t = str(tk or "").upper()
    if t in ADRS:
        return ADRS[t]
    if t[:-1] in ADRS and t[-1:] in ("D", "C"):
        return ADRS[t[:-1]]
    return t


def _num(x) -> float | None:
    """'$1,234' / '-$12' / '($12)' / '3.17' / 1.3 → número. '--', '' o None → None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip()
    neg = s.startswith("(") or s.startswith("-")
    s = re.sub(r"[^0-9.]", "", s)
    if not s or s == ".":
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def _fecha_us(s: str) -> str | None:
    for f in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(s).strip(), f).date().isoformat()
        except Exception:
            pass
    return None


# ---------- lectura de cada fuente (separada de la red para poder probarla) ----------
def leer_sorpresas(j: dict) -> list[dict]:
    """Nasdaq earnings-surprise → [{trimestre, fecha, eps, esperado, sorpresa_pct}] del más nuevo al más viejo."""
    rows = ((((j or {}).get("data") or {}).get("earningsSurpriseTable") or {}).get("rows")) or []
    out = []
    for r in rows:
        eps, esp = _num(r.get("eps")), _num(r.get("consensusForecast"))
        if eps is None:
            continue
        sor = _num(r.get("percentageSurprise"))
        if sor is None and esp:
            sor = (eps - esp) / abs(esp) * 100
        out.append({"trimestre": str(r.get("fiscalQtrEnd") or ""), "fecha": _fecha_us(r.get("dateReported") or ""),
                    "eps": eps, "esperado": esp, "sorpresa_pct": round(sor, 1) if sor is not None else None})
    out.sort(key=lambda x: x["fecha"] or "", reverse=True)
    return out


def leer_yahoo(j: dict) -> list[dict]:
    """Yahoo fundamentals-timeseries trimestral → [{fin, ventas, bruta, operativa, neta}] del más viejo al más nuevo."""
    campos = {"quarterlyTotalRevenue": "ventas", "quarterlyGrossProfit": "bruta", "quarterlyOperatingIncome": "operativa",
              "quarterlyNetIncome": "neta"}
    por_fin: dict[str, dict] = {}
    for r in (((j or {}).get("timeseries") or {}).get("result")) or []:
        tipo = ((r.get("meta") or {}).get("type") or [None])[0]
        if tipo not in campos:
            continue
        for x in r.get(tipo) or []:
            if not x or not x.get("asOfDate"):
                continue
            v = _num((x.get("reportedValue") or {}).get("raw"))
            if v is not None:
                por_fin.setdefault(x["asOfDate"], {"fin": x["asOfDate"]})[campos[tipo]] = v
    return sorted((p for p in por_fin.values() if p.get("ventas")), key=lambda p: p["fin"])


def leer_nasdaq_financials(j: dict) -> list[dict]:
    """Nasdaq financials trimestral (4 trimestres) → mismo formato que leer_yahoo."""
    t = (((j or {}).get("data") or {}).get("incomeStatementTable")) or {}
    heads = t.get("headers") or {}
    cols = [k for k in sorted(heads, key=lambda k: int(re.sub(r"\D", "", k) or 0)) if k != "value1"]
    filas = {str(r.get("value1") or "").strip().lower(): r for r in t.get("rows") or []}
    nombres = {"ventas": "total revenue", "bruta": "gross profit", "operativa": "operating income", "neta": "net income"}
    out = []
    for k in cols:
        fin = _fecha_us(heads.get(k) or "")
        if not fin:
            continue
        p = {"fin": fin}
        for campo, nom in nombres.items():
            v = _num((filas.get(nom) or {}).get(k))
            if v is not None:
                p[campo] = v * 1000  # Nasdaq da miles
        if p.get("ventas"):
            out.append(p)
    return sorted(out, key=lambda p: p["fin"])


# ---------- red ----------
def _get(url: str):
    from ..datos.gratis import _S
    return _S.get(url, headers=UA, timeout=25)


def bajar(sym: str) -> dict | None:
    """Lo que hay del último balance de `sym` (None si no se pudo leer nada; {} si no hay datos)."""
    out: dict = {"simbolo": sym}
    ok = False
    try:
        out["sorpresas"] = leer_sorpresas(_get(f"https://api.nasdaq.com/api/company/{sym}/earnings-surprise").json())[:4]
        ok = True
    except Exception as ex:
        print(f"[balances] {sym} consenso: {ex}")
    trim = []
    try:
        tipos = "quarterlyTotalRevenue,quarterlyGrossProfit,quarterlyOperatingIncome,quarterlyNetIncome"
        p2 = int(time.time())
        r = _get(f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym.replace('.', '-')}"
                 f"?type={tipos}&period1={p2 - 3 * 365 * 86400}&period2={p2}")
        trim = leer_yahoo(r.json())
        ok = True
    except Exception as ex:
        print(f"[balances] {sym} Yahoo: {ex}")
    if len(trim) < 2:
        try:
            n = leer_nasdaq_financials(_get(f"https://api.nasdaq.com/api/company/{sym}/financials?frequency=2").json())
            if len(n) > len(trim):
                trim = n
            ok = True
        except Exception as ex:
            print(f"[balances] {sym} Nasdaq: {ex}")
    out["trimestres"] = trim[-6:]
    return out if ok else None


# ---------- análisis ----------
def _pct(a, b):
    return (a / b - 1) * 100 if a is not None and b not in (None, 0) and b > 0 else None


def _mismo_trimestre_anio_anterior(trim: list[dict]) -> dict | None:
    u = date.fromisoformat(trim[-1]["fin"])
    for p in reversed(trim[:-1]):
        if 330 <= (u - date.fromisoformat(p["fin"])).days <= 400:
            return p
    return None


def analizar(d: dict | None, hoy: date) -> dict | None:
    """{veredicto: bueno|malo|mixto|sin_datos, puntos, frase, fecha, nuevo, ...} del último balance."""
    if not d:
        return None
    sor = d.get("sorpresas") or []
    trim = d.get("trimestres") or []
    if not sor and len(trim) < 2:
        return {"veredicto": "sin_datos", "puntos": 0, "frase": "Sin datos gratis de su último balance."}
    pts, partes = 0, []
    out: dict = {}
    if sor:
        s = sor[0]
        out.update({"fecha": s["fecha"], "trimestre": s["trimestre"], "eps": s["eps"], "esperado": s["esperado"],
                    "sorpresa_pct": s["sorpresa_pct"]})
        txt = f"ganó {_ar(s['eps'])} por acción"
        if s["esperado"] is not None:
            txt += f" contra {_ar(s['esperado'])} que esperaban los analistas"
            sp = s["sorpresa_pct"]
            if sp is not None:
                if sp >= 3:
                    pts += 1
                    txt += f" (le ganó a lo esperado por {_ar(sp, 0)}%)"
                elif sp <= -3:
                    pts -= 1
                    txt += f" (quedó {_ar(abs(sp), 0)}% abajo de lo esperado)"
                else:
                    txt += " (en línea con lo esperado)"
        partes.append(txt)
        con = [x for x in sor if x.get("sorpresa_pct") is not None]
        if len(con) >= 3:
            g = sum(1 for x in con if x["sorpresa_pct"] > 0)
            out["superadas"] = f"{g} de {len(con)}"
            if g == len(con):
                partes.append(f"superó lo esperado en los últimos {len(con)} balances")
            elif g == 0:
                partes.append(f"no llegó a lo esperado en ninguno de los últimos {len(con)}")
    if len(trim) >= 2:
        u = trim[-1]
        base = _mismo_trimestre_anio_anterior(trim)
        contra = "el mismo trimestre del año pasado" if base else "el trimestre anterior"
        base = base or trim[-2]
        out["fin_trimestre"] = u["fin"]
        cv, cn = _pct(u.get("ventas"), base.get("ventas")), _pct(u.get("neta"), base.get("neta"))
        out["ventas_pct"] = round(cv, 1) if cv is not None else None
        out["contra"] = "anual" if contra.startswith("el mismo") else "trimestral"
        bits = []
        if cv is not None:
            bits.append(f"ventas {'+' if cv >= 0 else ''}{_ar(cv, 0)}%")
            pts += 1 if cv >= 5 else -1 if cv <= -5 else 0
        if u.get("neta") is not None and base.get("neta") is not None:
            if base["neta"] <= 0 < u["neta"]:
                bits.append("pasó de pérdida a ganancia")
                pts += 1
            elif u["neta"] <= 0 < base["neta"]:
                bits.append("pasó de ganancia a pérdida")
                pts -= 1
            elif cn is not None:
                bits.append(f"ganancia {'+' if cn >= 0 else ''}{_ar(cn, 0)}%")
                pts += 1 if cn >= 10 else -1 if cn <= -10 else 0
            elif u["neta"] < 0:
                bits.append("sigue dando pérdida")
                pts -= 1
        if bits:
            partes.append(", ".join(bits) + f" contra {contra}")
        if u.get("ventas"):
            mn = u.get("neta") / u["ventas"] * 100 if u.get("neta") is not None else None
            mb = (base.get("neta") / base["ventas"] * 100) if base.get("neta") is not None and base.get("ventas") else None
            mo = u.get("operativa") / u["ventas"] * 100 if u.get("operativa") is not None else None
            if mn is not None:
                out["margen_neto"] = round(mn, 1)
                m = f"de cada 100 que vende le quedan {_ar(mn, 0)} de ganancia"
                if mb is not None and abs(mn - mb) >= 2:
                    m += f" (antes {_ar(mb, 0)})"
                    pts += 1 if mn > mb else -1
                partes.append(m)
            elif mo is not None:
                partes.append(f"margen operativo {_ar(mo, 0)}%")
    out["puntos"] = pts
    out["veredicto"] = "bueno" if pts >= 2 else "malo" if pts <= -2 else "mixto"
    # 14/12/2026 (SPCE): "balance bueno" para una empresa que vendió US$0,4 millones y perdió 137 veces eso. Perder menos de
    # lo esperado o vender +219% sobre casi nada no hace bueno un balance que sigue en pérdida: como mucho, mixto.
    if out["veredicto"] == "bueno" and len(trim) >= 2 and (trim[-1].get("neta") or 0) < 0:
        out["veredicto"] = "mixto"
        partes.append("sigue perdiendo plata")
    f = out.get("fecha") or out.get("fin_trimestre")
    out["nuevo"] = bool(out.get("fecha") and (hoy - date.fromisoformat(out["fecha"])).days <= 4)
    cuando = f"presentado el {f[8:10]}/{f[5:7]}/{f[2:4]}" if out.get("fecha") else (f"trimestre al {f[8:10]}/{f[5:7]}/{f[2:4]}" if f else "")
    nombre = {"bueno": "bueno", "malo": "flojo", "mixto": "mixto"}[out["veredicto"]]
    out["frase"] = (f"Último balance ({cuando}): " if cuando else "Último balance: ") + "; ".join(partes) + f". Lectura: balance {nombre}."
    return out


def _ar(x, d=2):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------- almacén ----------
def actualizar(a, tickers: list[str], hoy: date, maximo: int = 30) -> dict:
    """Refresca (cada 3 días, o si hubo balance en el calendario desde la última vez) y devuelve {ticker: análisis}."""
    tabla = a.get(CLAVE) or {}
    eventos = (a.get("eventos/eeuu") or {}).get("eventos") or []
    pend = []
    for tk in dict.fromkeys(str(t).upper() for t in tickers if t):
        sym = simbolo(tk)
        if not sym or sym in NO_EMPRESA:
            continue
        x = tabla.get(sym) or {}
        ult = x.get("bajado") or ""
        hubo = any(e.get("tipo") == "balance" and e.get("ticker") in (sym, tk) and ult < str(e.get("fecha") or "") <= hoy.isoformat()
                   for e in eventos)
        if not ult or ult <= (hoy - timedelta(days=REFRESCO_DIAS)).isoformat() or hubo:
            pend.append(sym)
    for sym in pend[:maximo]:
        d = bajar(sym)
        if d is not None:
            tabla[sym] = {**d, "bajado": hoy.isoformat()}
    if pend:
        a.put(CLAVE, tabla)
    out = {}
    for tk in tickers:
        sym = simbolo(tk)
        r = analizar(tabla.get(sym), hoy) if sym in tabla else None
        if r:
            out[str(tk).upper()] = {**r, "simbolo": sym}
    return out
