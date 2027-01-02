"""El Bibliotecario (20/11, pedido de Clau): un analista que aprende de los libros que Clau le pasa y lo enseña al resto
de la mesa en forma práctica y con palabras sencillas.

Cómo funciona:
- Cada libro es un archivo en config/biblioteca/ (resumen con palabras propias, nunca copia del texto): sus ideas, cómo se
  aplican en la mesa y, si se pueden medir con datos, las reglas.
- Lo que se puede medir se mide con datos reales (SEC + Yahoo, gratis) y se prueba con historia antes de votar, como
  cualquier otro analista. Mientras no esté probado, opina pero no vota.
- Enseña: agrega a la ficha en frío de cada CEDEAR "📚 Graham: ..." (cuántos criterios cumple, si hay margen de
  seguridad), y la lección de la semana en el informe del viernes, elegida según lo que pasó en el mercado.

Primer libro: El inversor inteligente (Benjamin Graham). Para sumar un libro: un .yaml nuevo con el mismo formato.
"""
from __future__ import annotations

import math

import numpy as np
from datetime import date, timedelta
from pathlib import Path

import yaml

from ..nucleo.config import RAIZ

CLAVE = "biblioteca/graham"


def libros() -> list[dict]:
    out = []
    for p in sorted((RAIZ / "config" / "biblioteca").glob("*.yaml")):
        try:
            out.append(yaml.safe_load(p.read_text(encoding="utf-8")) | {"archivo": p.name})
        except Exception as ex:
            print(f"[biblioteca] {p.name}: {ex}")
    return out


def _graham_cfg() -> dict:
    for lb in libros():
        if (lb.get("reglas") or {}).get("defensivo"):
            return {r["clave"]: r for r in lb["reglas"]["defensivo"]}
    return {}


# ---------------- datos de la SEC (solo lo publicado hasta cada fecha: sirve para probar con historia) ----------------
def _anuales(unidades: list[dict]) -> list[tuple[str, str, float]]:
    """(fin, publicado, valor) de los años fiscales (períodos de ~1 año), la primera publicación de cada uno."""
    q: dict[str, tuple[str, float]] = {}
    for x in unidades or []:
        if not (x.get("start") and x.get("end") and x.get("filed")):
            continue
        d = (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days
        if 350 <= d <= 380:
            q[x["end"]] = min(q.get(x["end"], (x["filed"], x["val"])), (x["filed"], x["val"]))
    return sorted((e, f, v) for e, (f, v) in q.items())


def _instantes(unidades: list[dict]) -> list[tuple[str, str, float]]:
    """(fecha, publicado, valor) de los saldos de balance (sin 'start'), la primera publicación."""
    q: dict[str, tuple[str, float]] = {}
    for x in unidades or []:
        if x.get("start") or not (x.get("end") and x.get("filed")):
            continue
        q[x["end"]] = min(q.get(x["end"], (x["filed"], x["val"])), (x["filed"], x["val"]))
    return sorted((e, f, v) for e, (f, v) in q.items())


def datos_sec(cik: str) -> dict | None:
    from .fundamentos import hechos
    j = hechos(cik)
    g = j.get("facts", {}).get("us-gaap", {})
    u = lambda k, un="USD": ((g.get(k) or {}).get("units") or {}).get(un) or []
    prim = lambda *ks, un="USD": next((u(k, un) for k in ks if u(k, un)), [])

    def reciente(*ks):  # 20/11 (ORCL): de varias etiquetas, la que tiene el dato más nuevo (algunas empresas cambian de etiqueta)
        xs = [_instantes(u(k)) for k in ks]
        xs = [x for x in xs if x]
        return max(xs, key=lambda x: x[-1][0]) if xs else []

    def anual_reciente(*ks):  # 02/12: igual que `reciente`, para datos anuales
        xs = [_anuales(u(k)) for k in ks]
        xs = [x for x in xs if x]
        return max(xs, key=lambda x: (x[-1][0], len(x))) if xs else []
    s = {
        "eps": _anuales(prim("EarningsPerShareDiluted", "EarningsPerShareBasic", un="USD/shares")),
        # 20/11: la ganancia total (no por acción) para estabilidad y crecimiento: la ganancia por acción publicada no se
        # corrige por los desdoblamientos (NVDA: 11,93 en 2024 y 2,94 en 2025 por el split 10 a 1)
        "ganancia": _anuales(prim("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic")),
        "ventas": _anuales(prim("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet")),
        "div": _anuales(prim("CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid", un="USD/shares")),
        "div_pagados": _anuales(prim("PaymentsOfDividendsCommonStock", "PaymentsOfDividends")),
        "act_corr": _instantes(u("AssetsCurrent")), "pas_corr": _instantes(u("LiabilitiesCurrent")),
        "deuda_lp": reciente("LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations", "LongTermNotesPayable", "SeniorNotes"),
        "patrimonio": _instantes(prim("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")),
        "acciones": _instantes(((j.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}).get("units") or {}).get("shares") or []),
        # 20/11 (Greenblatt y Buffett): ganancia operativa, activos e inmuebles/equipos
        "ebit": _anuales(prim("OperatingIncomeLoss")),
        "activos": _instantes(u("Assets")),
        "ppe": reciente("PropertyPlantAndEquipmentNet"),
        # 20/11 (Lynch): caja para la "caja neta por acción"
        "caja": reciente("CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments", "Cash"),
        # 02/12 (Buffett: cartas, Buffett y los estados contables, Buffettología): márgenes, gastos, intereses,
        # amortizaciones e inversión en bienes de uso, para la ventaja duradera y el rendimiento para el dueño
        "bruto": anual_reciente("GrossProfit"),
        "costo": anual_reciente("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"),
        "gastos_adm": anual_reciente("SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"),
        "intereses": anual_reciente("InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestPaidNet"),
        "amortizacion": anual_reciente("DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                                       "DepreciationAmortizationAndAccretionNet", "Depreciation"),
        "capex": anual_reciente("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"),
    }
    return s if len(s["eps"]) >= 3 else None


def evaluar(s: dict, precio: float, hasta: str | None = None) -> dict | None:
    """Los 7 criterios del inversor defensivo y el número de Graham, con lo publicado hasta `hasta` (default: todo)."""
    cfg = _graham_cfg()
    h = hasta or "9999"
    pub = lambda k: [(e, v) for e, f, v in s.get(k) or [] if f <= h]
    ult = lambda k: (pub(k) or [(None, None)])[-1][1]
    eps = pub("eps")
    if len(eps) < 3 or not precio:
        return None
    ac, pc, dlp, pat, acc = ult("act_corr"), ult("pas_corr"), ult("deuda_lp"), ult("patrimonio"), ult("acciones")
    gan = pub("ganancia")
    if len(gan) >= 3 and acc:  # por acción con las acciones de hoy: así los desdoblamientos no rompen la serie
        eps10 = [v / acc for _, v in gan[-10:]]
        eps_ult = gan[-1][1] / acc
    else:
        eps10 = [v for _, v in eps[-10:]]
        eps_ult = eps[-1][1]
    eps3 = sum(eps10[-3:]) / 3
    ventas = ult("ventas")
    bvps = pat / acc if pat and acc else None
    divs = pub("div") or pub("div_pagados")
    anios_div = len([1 for _, v in divs[-10:] if v and v > 0])
    crit = {}
    crit["tamano"] = (ventas or 0) >= float(cfg.get("tamano", {}).get("minimo_ventas_usd", 2e9))
    crit["solidez"] = bool(ac and pc and ac / pc >= cfg.get("solidez", {}).get("ratio_corriente", 2.0))
    crit["deuda"] = bool(ac and pc and (dlp or 0) <= (ac - pc)) if ac and pc else False
    crit["estabilidad"] = all(v > 0 for v in eps10)
    crit["dividendos"] = bool(divs) and anios_div >= min(len(divs[-10:]), 10) and anios_div >= 3
    viejo = sum(eps10[:3]) / 3 if len(eps10) >= 6 else None
    crit["crecimiento"] = bool(viejo and viejo > 0 and eps3 / viejo - 1 >= cfg.get("crecimiento", {}).get("crec_min", 0.33))
    pe3 = precio / eps3 if eps3 > 0 else None
    pb = precio / bvps if bvps and bvps > 0 else None
    crit["precio"] = bool(pe3 and pe3 <= 15 and (pb is None or pe3 * pb <= 22.5))
    ng = math.sqrt(22.5 * eps_ult * bvps) if bvps and bvps > 0 and eps_ult > 0 else None
    return {"cumple": sum(crit.values()), "criterios": crit, "pe3": round(pe3, 1) if pe3 else None, "pb": round(pb, 2) if pb else None,
            "numero_graham": round(ng, 2) if ng else None, "margen_pct": round((ng / precio - 1) * 100) if ng else None,
            "anios_eps": len(eps10), "al": eps[-1][0]}


def frase(ev: dict | None) -> str:
    """En criollo, para la ficha en frío."""
    if not ev:
        return ""
    cfg = _graham_cfg()
    si = [k for k, v in ev["criterios"].items() if v]
    no = [k for k, v in ev["criterios"].items() if not v]
    corto = {"tamano": "grande", "solidez": "finanzas sólidas", "deuda": "poca deuda", "estabilidad": "gana todos los años",
             "dividendos": "paga dividendos", "crecimiento": "crece", "precio": "precio moderado"}
    t = f"📚 Graham (El inversor inteligente): cumple {ev['cumple']} de 7 criterios del inversor defensivo"
    if si:
        t += f" (sí: {', '.join(corto[k] for k in si)}"
        t += f"; no: {', '.join(corto[k] for k in no)})" if no else ")"
    if ev.get("margen_pct") is not None:
        m = ev["margen_pct"]
        t += (f". Margen de seguridad: según su fórmula valdría {m}% más que el precio" if m > 0 else
              f". Sin margen de seguridad: el precio está {abs(m)}% arriba de lo que valdría según su fórmula")
    elif cfg:
        t += ". Su fórmula de valor no se puede calcular (pierde plata o patrimonio negativo)"
    # 22/12, prueba corregida (deshace los desdoblamientos): 1.691 balances de 136 empresas (2010-2025), a 12 meses contra el S&P 500
    return t + (". Probado: las que cumplen 5 o más le ganaron al S&P 53 de cada 100 veces a un año, casi lo mismo que tirar una moneda."
                " Sirve para conocer la empresa, no para decidir la compra: dato, no voto.")


def actualizar(a, universo: list[str], hoy: date, maximo: int = 25, solo: bool = False) -> dict:
    """Semanal por empresa (la SEC pide no abusar). Usa el precio en dólares que ya guardó fundamentos.
    `solo`=True (02/12, revisión de la mañana): solo los de `universo`, sin sumar los del panel."""
    from concurrent.futures import ThreadPoolExecutor
    from .fundamentos import NO_EMPRESA, _ciks
    from ..datos.gratis import yahoo_varios
    tabla = a.get(CLAVE) or {}
    fund = a.get("fundamentos/cedears") or {}
    # 20/11: también los CEDEARs del panel que no están en el universo de fundamentos (NVDA, MU, KO, MSFT faltaban)
    pan = (a.get("ui/panel") or {}).get("titulos") or {}
    extra = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))] if universo and not solo else []
    emp = list(dict.fromkeys([t for t in list(universo) + extra if t not in NO_EMPRESA]))
    viejo = (hoy - timedelta(days=7)).isoformat()
    pend = [t for t in emp if (tabla.get(t) or {}).get("sec_fecha", "") < viejo][:maximo]
    if pend:
        try:
            cik = _ciks()
        except Exception as ex:
            print(f"[biblioteca] SEC: {ex}")
            cik, pend = {}, []  # 23/12: sin el listado no se toca nada

        def uno(t):
            c = cik.get(t.replace(".", "-"))
            try:
                return t, (datos_sec(c) if c else None)
            except Exception as ex:
                print(f"[biblioteca] {t}: {ex}")
                return t, False
        faltan = [t for t in pend if not (fund.get(t) or {}).get("precio_usd")]
        bono = tasa_bono_eeuu()
        px = {k: v.get("precio") for k, v in (yahoo_varios(faltan) if faltan else {}).items()}
        with ThreadPoolExecutor(4) as ex:
            for t, s in ex.map(uno, pend):
                if s is False:
                    continue
                pr = (fund.get(t) or {}).get("precio_usd") or px.get(t)
                ev = evaluar(s, pr) if s and pr else None
                ly = evaluar_lynch(s, pr, ticker=t) if s and pr else None
                qa = evaluar_calidad(s, pr, ticker=t) if s and pr else None
                bf = evaluar_buffett(s, pr, ticker=t, tasa_bono=bono) if s and pr else None
                tabla[t] = {"sec_fecha": hoy.isoformat(), **({"ev": ev, "frase": frase(ev)} if ev else {"sin_datos": True}),
                            **({"lynch": ly, "frase_lynch": frase_lynch(ly)} if ly else {}),
                            **({"calidad": qa, "frase_calidad": frase_calidad(qa)} if qa else {}),
                            **({"buffett": bf, "frase_buffett": frase_buffett(bf)} if bf else {})}
    a.put(CLAVE, tabla)
    print(f"[biblioteca] Graham: {len(pend)} empresas revisadas")
    return tabla


def de(a, ticker: str) -> str:
    t = ticker.upper()
    tabla = a.get(CLAVE) or {}
    x = tabla.get(t) or (tabla.get(t[:-1]) if t[-1:] in ("D", "C") else None) or {}
    # 22/12: las frases se arman acá (las guardadas, de hasta 7 días, pueden traer el dato viejo de la prueba)
    fr = frase(x.get("ev")) if x.get("ev") else x.get("frase")
    fl = frase_lynch(x["lynch"]) if x.get("lynch") else x.get("frase_lynch")
    fc = frase_calidad(x["calidad"]) if x.get("calidad") else x.get("frase_calidad")
    fb = frase_buffett(x["buffett"]) if (x.get("buffett") or {}).get("senales") else x.get("frase_buffett")
    return " ".join(f for f in (fr, fl, fc, fb) if f)


def buffett_de(a, ticker: str) -> dict | None:
    """02/12: lo que dice el analista 🎩 Buffett de un CEDEAR (acepta el símbolo con D o C al final)."""
    t = ticker.upper()
    tabla = a.get(CLAVE) or {}
    x = tabla.get(t) or (tabla.get(t[:-1]) if t[-1:] in ("D", "C") else None) or {}
    return x.get("buffett")


def leccion(situaciones: list[str], semana: int) -> dict | None:
    """La lección de la semana: una de las ideas que encajan con lo que pasó; si no hay, cualquiera. Siempre rota.

    02/01/2027: antes, con una situación, salía siempre la primera idea que encajaba (la misma todas las semanas) y los
    libros nuevos no aparecían nunca. Se ordenan primero la idea 1 de cada libro, después la 2..., así cambia de libro."""
    ideas = [(lb, i) for _, lb, i in sorted(((n, lb, i) for lb in libros() for n, i in enumerate(lb.get("ideas") or [])),
                                            key=lambda x: x[0])]
    if not ideas:
        return None
    elegibles = next((e for s in situaciones if (e := [x for x in ideas if s in (x[1].get("situaciones") or [])])), ideas)
    lb, i = elegibles[semana % len(elegibles)]
    return {"libro": lb["titulo"], "autor": lb["autor"], **i}


# ---------------- Peter Lynch (Batiendo a Wall Street) ----------------
# empresas con financiera propia: su caja y su deuda mezclan las de la financiera (Lynch lo advierte)
FINANCIERA_PROPIA = {"F", "GM", "HOG", "CAT", "DE", "TM", "HMC", "STLA", "CNH", "PCAR", "AXP"}


def evaluar_lynch(s: dict, precio: float, hasta: str | None = None, ticker: str | None = None) -> dict | None:
    """PEG, deuda sobre patrimonio, caja neta, recompra de acciones y la categoría de Lynch, con lo publicado hasta `hasta`."""
    h = hasta or "9999"
    pub = lambda k: [(e, v) for e, f, v in s.get(k) or [] if f <= h]
    ult = lambda k: (pub(k) or [(None, None)])[-1][1]
    gan = [v for _, v in pub("ganancia")]
    acc_s = [v for _, v in pub("acciones")]
    acc = acc_s[-1] if acc_s else None
    if len(gan) < 4 or not acc or not precio:
        return None
    eps = gan[-1] / acc
    pe = precio / eps if eps > 0 else None
    base = gan[-4]
    crec = (gan[-1] / base) ** (1 / 3) - 1 if base > 0 and gan[-1] > 0 else None  # crecimiento anual de 3 años
    peg = pe / (crec * 100) if pe and crec and crec > 0 else None
    pat, dlp, caja = ult("patrimonio"), ult("deuda_lp") or 0, ult("caja")
    dpat = dlp / pat if pat and pat > 0 else None
    # caja neta por acción / precio. Solo con balance clasificado (activo y pasivo corriente): bancos, brokers y las
    # automotrices con financiera propia (IBKR, F, GM) mezclan la plata de los clientes y la deuda de la financiera (20/11)
    caja_neta = ((caja or 0) - dlp) / acc / precio if caja is not None and ult("act_corr") and ult("pas_corr") and (ticker or "").upper() not in FINANCIERA_PROPIA else None
    # recompra: acciones de hace ~1 año contra hoy (se ignoran saltos de más de 40%: desdoblamientos)
    a_ = pub("acciones")
    hace = [v for e, v in a_ if a_ and e <= str(int(a_[-1][0][:4]) - 1) + a_[-1][0][4:]]
    camb = acc / hace[-1] - 1 if hace and hace[-1] else None
    recompra = camb is not None and -0.40 < camb <= -0.02
    ult5 = gan[-5:]
    vol = (np.std(ult5) / (abs(np.mean(ult5)) + 1e-9)) if len(ult5) >= 4 else 0
    if any(v <= 0 for v in gan[-3:-1]) and gan[-1] > 0:
        cat = "recuperacion"
    elif vol > 0.8:
        cat = "ciclica"
    elif crec is not None and crec >= 0.20:
        cat = "rapida"
    elif crec is not None and crec >= 0.10:
        cat = "robusta"
    else:
        cat = "lenta"
    return {"pe": round(pe, 1) if pe else None, "crec_pct": round(crec * 100, 1) if crec is not None else None,
            "peg": round(peg, 2) if peg else None, "deuda_patrimonio": round(dpat, 2) if dpat is not None else None,
            "caja_neta_pct": round(caja_neta * 100, 1) if caja_neta is not None else None, "recompra": recompra,
            "acciones_1a_pct": round(camb * 100, 1) if camb is not None and -0.4 < camb < 0.4 else None, "categoria": cat}


CAT_LYNCH = {"rapida": "de crecimiento rápido (gana 20%+ por año)", "robusta": "robusta (crece 10-20% por año)",
             "lenta": "de crecimiento lento", "ciclica": "cíclica (sus ganancias suben y bajan con el ciclo)",
             "recuperacion": "en recuperación (volvió a ganar plata)"}


def frase_lynch(ev: dict | None, probado: dict | None = None) -> str:
    if not ev:
        return ""
    p = [f"📚 Lynch (Batiendo a Wall Street): empresa {CAT_LYNCH[ev['categoria']]}"]
    if ev.get("peg") is not None:
        p.append(f"PEG {str(ev['peg']).replace('.', ',')}" + (" (barata para lo que crece)" if ev["peg"] < 1 else " (cara para lo que crece)" if ev["peg"] > 2 else ""))
    if ev.get("deuda_patrimonio") is not None:
        p.append("poca deuda" if ev["deuda_patrimonio"] < 0.33 else "mucha deuda" if ev["deuda_patrimonio"] > 1 else "deuda moderada")
    if ev.get("caja_neta_pct") is not None and ev["caja_neta_pct"] > 10:
        p.append(f"caja neta de {str(ev['caja_neta_pct']).replace('.', ',')}% del precio")
    if ev.get("recompra"):
        p.append(f"recompra acciones ({str(ev['acciones_1a_pct']).replace('.', ',')}% en un año)")
    # 23/12, prueba corregida (deshace los desdoblamientos, sin extranjeras): 3.093 balances de 215 empresas (2009-2025), a 12 meses contra el S&P 500
    pr = []
    if (ev.get("caja_neta_pct") or 0) > 10:
        pr.append("con caja neta así (sin bancos ni financieras) le ganaron al S&P 49 de cada 100 veces: sin ventaja a un año")
    if es_combo_lynch(ev):
        pr.append("crece, PEG menor a 1 y poca deuda: le ganaron al S&P 53 de cada 100 veces (+2,4%, puede ser azar)")
    if ev["categoria"] == "ciclica":
        pr.append("las cíclicas quedaron 5,6% abajo del S&P (le ganaron 43 de cada 100)")
    if (ev.get("deuda_patrimonio") or 0) > 1:
        pr.append("con mucha deuda quedaron 0,9% abajo del S&P (le ganaron 48 de cada 100)")
    return ", ".join(p) + "." + (" Probado: " + "; ".join(pr) + "." if pr else "") + " Mirada de un año: dato, no voto."


def es_combo_lynch(ev: dict | None) -> bool:
    return bool(ev and ev["categoria"] in ("rapida", "robusta") and ev.get("peg") is not None and ev["peg"] < 1
                and (ev.get("deuda_patrimonio") or 0) < 0.33)


def revision_libros(almacen, ticker: str, grupo: str | None) -> list[str]:
    """20/11 (Clau: "que todos aprendan estas reglas… siempre analizar todo"): lo que dicen los libros probados sobre
    este papel hoy, para que acompañe a TODA propuesta (Comité y posiciones). Solo lo que pasó la prueba con historia."""
    t = ticker.upper()
    base = t[:-1] if t[-1:] in ("D", "C") and grupo == "cedears" else t
    out = []
    try:  # Marks: termómetro del ciclo
        term = almacen.get("ciclo/termometro") or {}
        x = term.get("argentina") if grupo in ("acciones", "bonos", "ons") else term.get("eeuu")
        if x and x.get("texto"):
            out.append("🌡️ Marks: " + x["texto"])
    except Exception:
        pass
    try:  # Kostolany: fase del huevo
        k = almacen.get("posiciones/kostolany") or {}
        hit = next((y for y in k.get("lista") or [] if y["ticker"] == base), None)
        if hit:
            out.append(f"🥚 Kostolany: está en fase de pánico (cayó {abs(hit['r20']):.0f}% en un mes con {str(hit['vol']).replace('.', ',')} veces su volumen):"
                       " históricamente, buen momento para comprar a 3 meses.")
    except Exception:
        pass
    if grupo == "cedears":
        g = de(almacen, base)
        if g:
            out.append(g)
        out.append("📗 Bogle: una acción suelta le ganó al índice solo 44 de cada 100 veces a un año; que sea la parte chica (satélite) de la cartera.")
    return out


# ---------------- Greenblatt (El pequeño libro que bate al mercado) y Buffett (The Warren Buffett Way) ----------------
def evaluar_calidad(s: dict, precio: float, hasta: str | None = None, ticker: str | None = None) -> dict | None:
    """Fórmula mágica de Greenblatt (rendimiento de la ganancia operativa sobre el valor de la empresa y retorno sobre el
    capital) y los números de Buffett (retorno sobre el patrimonio parejo y alto, poca deuda), con lo publicado hasta `hasta`."""
    h = hasta or "9999"
    pub = lambda k: [(e, v) for e, f, v in s.get(k) or [] if f <= h]
    ult = lambda k: (pub(k) or [(None, None)])[-1][1]
    ebit, gan, pat = pub("ebit"), [v for _, v in pub("ganancia")], ult("patrimonio")
    acc, caja, dlp = ult("acciones"), ult("caja") or 0, ult("deuda_lp") or 0
    ac, pc, ppe = ult("act_corr"), ult("pas_corr"), ult("ppe")
    if not ebit or not acc or not precio:
        return None
    e = ebit[-1][1]
    ev = precio * acc + dlp - caja
    ey = e / ev if ev > 0 else None
    capital = ((ac or 0) - (pc or 0)) + (ppe or 0) if ac and pc and ppe else None
    roc = e / capital if capital and capital > 0 else None
    pats = [v for _, v in pub("patrimonio")][-4:]
    roes = [g / p for g, p in zip(gan[-3:], pats[-3:]) if p and p > 0] if len(gan) >= 3 and len(pats) >= 3 else []
    if (ticker or "").upper() in FINANCIERA_PROPIA:
        ey = roc = None
    return {"ey": round(ey * 100, 1) if ey is not None else None, "roc": round(roc * 100) if roc is not None else None,
            "roe_min": round(min(roes) * 100, 1) if len(roes) == 3 else None,
            "deuda_patrimonio": round(dlp / pat, 2) if pat and pat > 0 else None}


def es_formula_magica(q: dict | None) -> bool:
    return bool(q and q.get("ey") is not None and q.get("roc") is not None and q["ey"] >= 8 and q["roc"] >= 25)


def es_buffett(q: dict | None) -> bool:
    return bool(q and (q.get("roe_min") or 0) >= 15 and q.get("deuda_patrimonio") is not None and q["deuda_patrimonio"] < 0.5)


def frase_calidad(q: dict | None) -> str:
    """23/12, prueba corregida: 3.093 balances de 215 empresas (2009-2025), a 12 meses contra el S&P 500."""
    if not q:
        return ""
    p = []
    if es_formula_magica(q):
        p.append(f"📚 Greenblatt: cumple la fórmula mágica (rinde {str(q['ey']).replace('.', ',')}% sobre lo que vale y {q['roc']}% sobre su capital);"
                 " probado: le ganaron al S&P 51 de cada 100 veces (+0,6%): sin ventaja a un año")
    if es_buffett(q):
        p.append(f"📚 Buffett: gana {str(q['roe_min']).replace('.', ',')}%+ sobre su patrimonio los últimos 3 años y debe poco;"
                 " probado: le ganaron al S&P 53 de cada 100 veces (+1,6%, puede ser azar)")
    return (". ".join(p) + ".") if p else ""


# ---------------- 🎩 Buffett (02/12, pedido de Clau: "incorporá los libros de Warren Buffett más importantes") ----------------
# Las cartas a los accionistas de Berkshire (The Essays of Warren Buffett), Buffett y la interpretación de los estados
# contables y Buffettología, resumidos en config/biblioteca/. Lo medible:
# - la VENTAJA DURADERA (el "foso"): 8 señales del balance, con umbrales de los libros;
# - el RENDIMIENTO PARA EL DUEÑO (ganancia + amortizaciones - inversión en bienes de uso) sobre lo que vale en bolsa,
#   al lado del bono a 10 años de EEUU;
# - un VALOR estimado con supuestos prudentes, para decir si hay margen de seguridad.
# Es mirada de un año o más: dato, no voto. No cambia MANTENER/VENDER (las posiciones a meses se venden solo por alarma,
# objetivo, plazo o hecho relevante).
FOSO = {  # señal: (texto si cumple, texto si no)
    "margen_bruto": ("margen bruto alto", "margen bruto bajo"),
    "gastos": ("pocos gastos de venta y administración", "muchos gastos de venta y administración"),
    "intereses": ("paga pocos intereses", "paga muchos intereses"),
    "margen_neto": ("margen neto alto", "margen neto bajo"),
    "ganancia_pareja": ("gana todos los años y cada vez más", "ganancia irregular"),
    "deuda": ("deuda que paga en menos de 4 años", "deuda grande para lo que gana"),
    "inversion": ("necesita invertir poco", "tiene que reinvertir mucho"),
    "roe": ("gana 15%+ sobre su patrimonio", "gana poco sobre su patrimonio"),
}
TASA_BONO = 4.3        # respaldo si no hay dato del bono a 10 años de EEUU (% anual)
DESCUENTO = 0.10       # tasa exigente para traer a hoy (Buffettología usa algo parecido)
CREC_TOPE = 0.12       # crecimiento máximo que se supone los primeros 10 años
CREC_FINAL = 0.03      # después, como la economía


def tasa_bono_eeuu() -> float:
    """El bono a 10 años de EEUU (Yahoo ^TNX), en % anual."""
    try:
        from ..datos.gratis import yahoo_vivo
        v = float(yahoo_vivo("^TNX").get("precio") or 0)
        return round(v, 2) if 0.5 < v < 15 else TASA_BONO
    except Exception:
        return TASA_BONO


def _por_anio(xs: list[tuple[str, float]]) -> dict[str, float]:
    return {e[:4]: v for e, v in xs}


def evaluar_buffett(s: dict, precio: float, hasta: str | None = None, ticker: str | None = None,
                    tasa_bono: float | None = None) -> dict | None:
    """Ventaja duradera (8 señales), rendimiento para el dueño y valor estimado, con lo publicado hasta `hasta`."""
    h = hasta or "9999"
    pub = lambda k: [(e, v) for e, f, v in s.get(k) or [] if f <= h]
    ult = lambda k: (pub(k) or [(None, None)])[-1][1]
    gan_s, ven_s = pub("ganancia"), pub("ventas")
    acc = ult("acciones")
    if len(gan_s) < 3 or not acc or not precio:
        return None
    gan = [v for _, v in gan_s]
    G, V, B_, C = _por_anio(gan_s), _por_anio(ven_s), _por_anio(pub("bruto")), _por_anio(pub("costo"))
    GA, I, E = _por_anio(pub("gastos_adm")), _por_anio(pub("intereses")), _por_anio(pub("ebit"))
    D, K = _por_anio(pub("amortizacion")), _por_anio(pub("capex"))
    anios = sorted(G)[-3:]  # los 3 últimos años con ganancia publicada
    for y in anios:  # el margen bruto, si no viene, sale de ventas - costo
        if y not in B_ and y in V and y in C:
            B_[y] = V[y] - C[y]
    tot = lambda d, ys: sum(d[y] for y in ys) if ys and all(y in d for y in ys) else None
    ven3, bru3, gan3 = tot(V, anios), tot(B_, anios), tot(G, anios)
    financiera = (ticker or "").upper() in FINANCIERA_PROPIA or not (ult("act_corr") and ult("pas_corr"))
    sen: dict[str, bool] = {}
    if ven3 and ven3 > 0 and bru3 is not None and not financiera:
        sen["margen_bruto"] = bru3 / ven3 >= 0.40
        ga3 = tot(GA, anios)
        if ga3 is not None and bru3 > 0:
            sen["gastos"] = ga3 / bru3 <= 0.30
    e3, i3 = tot(E, anios), tot(I, anios)
    dlp = ult("deuda_lp") or 0
    if e3 and e3 > 0 and not financiera:
        if i3 is not None:
            sen["intereses"] = i3 / e3 <= 0.15
        elif not I and dlp == 0:  # no informa intereses y no debe nada
            sen["intereses"] = True
    if ven3 and ven3 > 0 and gan3 is not None:
        sen["margen_neto"] = gan3 / ven3 >= 0.20
    g10 = gan[-10:]
    if len(g10) >= 5:
        sen["ganancia_pareja"] = all(v > 0 for v in g10) and g10[-1] > g10[0]
    if gan[-1] > 0 and not financiera:
        sen["deuda"] = dlp <= 4 * gan[-1]
    elif not financiera:
        sen["deuda"] = dlp == 0
    k3 = tot(K, anios)
    if k3 is not None and gan3 and gan3 > 0 and not financiera:
        sen["inversion"] = k3 <= 0.5 * gan3
    pats = [v for _, v in pub("patrimonio")][-3:]
    roes = [g / p for g, p in zip(gan[-3:], pats) if p and p > 0] if len(pats) == 3 else []
    if len(roes) == 3:
        sen["roe"] = min(roes) >= 0.15
    # rendimiento para el dueño (promedio de 3 años) sobre lo que vale en bolsa
    d3 = tot(D, anios)
    cap = precio * acc
    oe = (gan3 + d3 - k3) / len(anios) if gan3 is not None and d3 is not None and k3 is not None and not financiera else None
    rinde = oe / cap * 100 if oe is not None and cap > 0 else None
    # crecimiento de la ganancia de hasta 5 años (con tope) y valor estimado: 10 años creciendo y después 3%, al 10%
    g5 = gan[-6:]
    crec = (g5[-1] / g5[0]) ** (1 / (len(g5) - 1)) - 1 if len(g5) >= 4 and g5[0] > 0 and g5[-1] > 0 else None
    valor = margen = None
    if oe and oe > 0:
        g = min(max(crec or 0.0, 0.0), CREC_TOPE)
        flujo, vp = oe, 0.0
        for n in range(1, 11):
            flujo *= 1 + g
            vp += flujo / (1 + DESCUENTO) ** n
        vp += flujo * (1 + CREC_FINAL) / (DESCUENTO - CREC_FINAL) / (1 + DESCUENTO) ** 10
        valor = vp / acc
        margen = (valor / precio - 1) * 100
    tb = tasa_bono if tasa_bono else TASA_BONO
    return {"senales": sen, "cumple": sum(sen.values()), "evaluadas": len(sen),
            "foso": len(sen) >= 6 and sum(sen.values()) >= 6,
            "margen_bruto_pct": round(bru3 / ven3 * 100) if ven3 and bru3 is not None and ven3 > 0 else None,
            "margen_neto_pct": round(gan3 / ven3 * 100) if ven3 and gan3 is not None and ven3 > 0 else None,
            "roe_min": round(min(roes) * 100, 1) if len(roes) == 3 else None,
            "rinde_duenio": round(rinde, 1) if rinde is not None else None, "tasa_bono": tb,
            "crec_pct": round(crec * 100, 1) if crec is not None else None,
            "valor": round(valor, 2) if valor else None, "margen_pct": round(margen) if margen is not None else None,
            "financiera": financiera, "al": gan_s[-1][0]}


HISTORIA_CALIDAD = ("la calidad a buen precio le ganó al mercado entre 1963 y 2008 y desde 2009 quedó abajo; en empresas grandes casi no hubo ventaja")


def resumen_buffett(q: dict | None) -> str:
    """Corto, para la línea de la revisión de la mañana: '🎩 Buffett: con foso (7/8), precio razonable'."""
    if not q or not q.get("evaluadas"):
        return ""
    t = f"🎩 Buffett: {'con ventaja duradera' if q.get('foso') else 'sin ventaja duradera clara'} ({q['cumple']}/{q['evaluadas']})"
    m = q.get("margen_pct")
    if m is not None:
        t += (f", barata según la fórmula (valdría {m}% más)" if m >= 25 else
              ", precio razonable" if m >= 0 else f", cara ({abs(m)}% arriba de lo que valdría)" if m > -50 else ", muy cara para lo que deja")
    return t


def frase_buffett(q: dict | None) -> str:
    """En criollo, para la ficha en frío, el debate y el detalle de la revisión de la mañana."""
    if not q or not q.get("evaluadas"):
        return ""
    c = lambda x: str(x).replace(".", ",")
    si = [FOSO[k][0] for k, v in q["senales"].items() if v]
    no = [FOSO[k][1] for k, v in q["senales"].items() if not v]
    t = (f"🎩 Buffett (sus cartas y \"Buffett y los estados contables\"): {q['cumple']} de {q['evaluadas']} señales de ventaja duradera"
         + (" → tiene foso" if q.get("foso") else "") + (f" (sí: {', '.join(si)}" if si else " (")
         + (f"; no: {', '.join(no)})" if no and si else f"no: {', '.join(no)})" if no else ")"))
    if q.get("financiera"):
        t += ". Es banco o financiera: los márgenes y la deuda no se leen igual"
    if q.get("rinde_duenio") is not None:
        r, b = q["rinde_duenio"], q.get("tasa_bono") or TASA_BONO
        t += (f". Rendimiento para el dueño: {c(r)}% por año sobre lo que vale en bolsa, contra {c(b)}% del bono de EEUU a 10 años"
              + (" (le gana al bono)" if r >= b else " (el bono rinde más: tiene que crecer para justificar el precio)"))
    if q.get("margen_pct") is not None:
        m = q["margen_pct"]
        t += (f". Valor estimado (Buffettología, crecimiento {c(q['crec_pct'] if q.get('crec_pct') is not None else 0)}% con tope 12%, descontado al 10%): "
              + (f"valdría {m}% más que el precio según la fórmula (eso solo no dio ventaja)" if m >= 25 else
                 f"valdría {m}% más que el precio: poco margen" if m >= 0 else
                 f"el precio está {abs(m)}% arriba de lo que valdría"))
    # 23/12, prueba corregida y extendida (scripts/probar_foso_buffett.py y probar_foso_extendida.py). Nuestra fórmula, 2.893 balances de
    # 197 empresas (2009-2025): foso 44 de cada 100 a un año y 43 a cinco; no confirma el +5,2% que se mostraba. Límites: pocos casos,
    # solo EE. UU. y años malos para la calidad. Historia larga (Kenneth French, 1963-2026, mide rentabilidad, parecido al foso).
    pr = [HISTORIA_CALIDAD] if q.get("foso") else []
    return t + (". Historia: " + "; ".join(pr) if pr else "") + ". Describe la calidad de la empresa, para mirar a varios años: no decide una compra ni una venta."
