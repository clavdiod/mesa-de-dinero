"""Balances anuales de empresas que no son de EE.UU. (23/12/2026): Alibaba, TSMC, Vale, Petrobras, Shell, Toyota...

Presentan a la SEC un balance por año (20-F o 40-F), casi siempre con normas internacionales ("ifrs-full") y en su moneda. Está en el
mismo archivo que la mesa ya baja, con otros nombres. SOLO INFORMA, sin voto.
A propósito NO calcula P/E ni ganancia por acción: haría falta convertir la moneda y saber cuántas acciones locales son un ADR, y un
error ahí daría un número falso. Por eso tampoco activa el freno de "empresa que da pérdida" (ese usa eps_12m).
Compara los dos últimos años DENTRO del mismo balance: así no mezcla cifras corregidas después con las originales.
"""
from __future__ import annotations

from datetime import date

GANANCIA = {"ifrs-full": ("ProfitLossAttributableToOwnersOfParent", "ProfitLoss"),
            "us-gaap": ("NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss")}
VENTAS = {"ifrs-full": ("Revenue", "RevenueFromContractsWithCustomers"),
          "us-gaap": ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                      "RevenueFromContractWithCustomerIncludingAssessedTax")}
VIEJO, MUY_VIEJO = 490, 760  # días desde el cierre: con más de 16 meses ya tendría que haber otro balance; con más de 25 no se usa
MONEDA = {"USD": "dólares", "EUR": "euros", "CNY": "yuanes", "TWD": "dólares de Taiwán", "BRL": "reales", "JPY": "yenes", "GBP": "libras",
          "ARS": "pesos argentinos", "MXN": "pesos mexicanos", "CAD": "dólares canadienses", "INR": "rupias", "CHF": "francos suizos",
          "KRW": "wones", "HKD": "dólares de Hong Kong", "DKK": "coronas danesas", "SEK": "coronas suecas"}


def _dias(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _ultimo_par(facts: dict, claves: dict, hasta: str, moneda: str | None = None, fin: str | None = None) -> dict | None:
    """{fin, valor, antes, moneda, pub} del último año y el anterior, los dos del mismo balance."""
    mejor, orden = None, None
    for tax, ks in claves.items():
        for i, k in enumerate(ks):
            for mon, xs in ((facts.get(tax, {}).get(k) or {}).get("units") or {}).items():
                if moneda and mon != moneda:
                    continue
                an = [x for x in xs if x.get("start") and x.get("end") and x.get("filed") and x.get("val") is not None and x["filed"] <= hasta
                      and str(x.get("form", "")).startswith(("20-F", "40-F")) and 350 <= _dias(x["start"], x["end"]) <= 380
                      and (not fin or x["end"] == fin)]
                if not an:
                    continue
                u = max(an, key=lambda x: (x["end"], x["filed"]))
                previo = [x["val"] for x in xs if x.get("start") and x.get("filed") == u["filed"] and 350 <= _dias(x["start"], x["end"]) <= 380
                          and abs(_dias(x["end"], u["end"]) - 365) <= 10]
                # el año más nuevo; después, la moneda que trae los dos años (la traducción a dólares suele traer uno solo)
                o = (u["end"], bool(previo), -i)
                if orden is None or o > orden:
                    orden, mejor = o, {"fin": u["end"], "valor": u["val"], "antes": previo[0] if previo else None, "moneda": mon, "pub": u["filed"]}
    return mejor


def evaluar(j: dict, hoy: date | None = None, hasta: str = "9999") -> dict | None:
    """`j` = companyfacts de la SEC. None si no es una empresa de afuera o no hay un balance más o menos reciente."""
    facts = j.get("facts") or {}
    g = _ultimo_par(facts, GANANCIA, hasta)
    if not g or _dias(g["fin"], (hoy or date.today()).isoformat()) > MUY_VIEJO:
        return None
    v = _ultimo_par(facts, VENTAS, hasta, g["moneda"], g["fin"])
    return {"al": g["fin"], "pub": g["pub"], "moneda": g["moneda"], "ganancia": g["valor"], "ganancia_antes": g["antes"],
            "ventas_pct": round((v["valor"] / v["antes"] - 1) * 100, 1) if v and v["antes"] and v["antes"] > 0 else None}


def _monto(x: float) -> str:
    x = abs(x)
    n, u = (x / 1e6, "millones") if x >= 1e6 else (x, "")
    return f"{n:,.0f}".replace(",", ".") + (f" {u}" if u else "")


def frase(f: dict | None, hoy: date | None = None) -> str:
    if not f:
        return ""
    c = lambda x: str(x).replace(".", ",")
    a, m, d = f["al"].split("-")
    g, ant = f["ganancia"], f.get("ganancia_antes")
    t = f"{'ganó' if g >= 0 else 'perdió'} {_monto(g)} de {MONEDA.get(f['moneda'], f['moneda'])}"
    if ant is not None:
        if g > 0 and ant > 0:
            p = round((g / ant - 1) * 100)
            t += f" ({'+' if p >= 0 else ''}{p}% contra el año anterior)"
        elif g > 0:
            t += " (el año anterior había perdido)"
        elif g < 0 < ant:
            t += " (el año anterior había ganado)"
        elif g < 0 and ant < 0:
            t += f" (el año anterior perdió {_monto(ant)})"
    if f.get("ventas_pct") is not None:
        t += f"; ventas {'+' if f['ventas_pct'] >= 0 else ''}{c(f['ventas_pct'])}%"
    viejo = _dias(f["al"], (hoy or date.today()).isoformat()) > VIEJO
    return (f"Fundamentos (dato, sin voto): empresa de afuera de EE.UU., balance anual cerrado el {d}/{m}/{a}: {t}."
            + (" ⚠️ Es un dato viejo: todavía no aparece uno más nuevo en la SEC." if viejo else "")
            + " Sin P/E: publica en otra moneda o en acciones locales.")
