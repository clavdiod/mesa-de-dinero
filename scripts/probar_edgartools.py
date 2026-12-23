"""23/12/2026 (pedido de Clau): ¿edgartools suma algo a lo que la mesa ya lee de la SEC?

Solo lee fuentes públicas (SEC, OpenInsider). No usa IOL, ni la base de la mesa, ni secretos, y no cambia nada de la mesa.
  A. Balances: qué da hoy fundamentos.base_sec, qué hay en el archivo de la SEC sin librería (us-gaap o ifrs-full) y qué da edgartools.
  B. Compras de directivos (formulario 4, US$ 100.000 o más, 180 días): OpenInsider (lo de hoy) contra edgartools.
Deja el resultado en resultado_edgartools.json
"""
import json, time, traceback
from datetime import date, timedelta

import edgar
from edgar import Company, set_identity

from mesa.agentes import fundamentos as FU
from mesa.agentes.profesionales import compras_insiders
from mesa.datos.gratis import _S

set_identity(FU.H["User-Agent"])  # la misma identificación con la que la mesa ya entra a la SEC
CONTROL = "NVDA MSFT KO XOM JPM MELI".split()
AFUERA = ("BABA TSM VALE PBR NU ASML SAP SHEL BP AZN NVS TM HMC SONY JD BIDU NIO PDD SE GLOB ITUB BBD ABEV SPOT INFY RIO BHP UL HSBC NOK "
          "YPF GGAL BMA PAM VIST TGS CEPU BBAR SUPV TEO LOMA").split()
DIRECTIVOS = "INTC NKE UNH PFE KO ORCL CRM TGT PYPL MRK DOW OXY".split()
HOY, DESDE = date.today(), date.today() - timedelta(days=180)
CLAVES = {"us-gaap": ("NetIncomeLoss", "ProfitLoss"), "ifrs-full": ("ProfitLossAttributableToOwnersOfParent", "ProfitLoss")}
err = lambda ex: f"{type(ex).__name__}: {str(ex)[:140]}"


def crudo(cik):
    """Última ganancia anual en el archivo de la SEC, sin librería: {taxonomía, fin, valor, moneda}."""
    f = _S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", headers=FU.H, timeout=60).json().get("facts", {})
    mejor = None
    for tax, ks in CLAVES.items():
        for k in ks:
            for mon, xs in ((f.get(tax, {}).get(k) or {}).get("units") or {}).items():
                for x in xs:
                    if x.get("start") and 350 <= (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days <= 380:
                        if not mejor or x["end"] > mejor["fin"]:
                            mejor = {"tax": tax, "fin": x["end"], "valor": x["val"], "moneda": mon, "etiqueta": k}
    return mejor


def con_edgar(t):
    c = Company(t)
    out = {"formularios": None, "afuera": bool(getattr(c, "is_foreign", False))}
    try:  # XOM: cambió de número en la SEC y la mesa se quedó sin sus balances
        out["predecesor"] = str(c.predecessor)[:200] if c.predecessor else None
    except Exception as ex:
        out["predecesor"] = "FALLA " + err(ex)
    f = c.get_facts()
    if f is None:
        return {**out, "falla": "sin datos"}
    mejor = None
    for tax, ks in CLAVES.items():
        for k in ks:
            for x in f.query().by_concept(f"{tax}:{k}", exact=True).execute():
                if x.period_start and x.period_end and 350 <= (x.period_end - x.period_start).days <= 380 and x.numeric_value is not None:
                    if not mejor or str(x.period_end) > mejor["fin"]:
                        mejor = {"tax": tax, "fin": str(x.period_end), "valor": x.numeric_value, "moneda": x.unit}
    out["ganancia"] = mejor
    try:
        n = f.get_ttm_net_income()
        out["ttm"] = str(n)[:160] if n is not None else None
    except Exception as ex:
        out["ttm"] = "FALLA " + err(ex)
    return out


def directivos(t):
    r = {"hoy": None, "edgar": None}
    try:
        r["hoy"] = sorted({(c["operacion"], round(c["valor"])) for c in compras_insiders(t, 180, 100_000)})
    except Exception as ex:
        r["hoy_falla"] = err(ex)
    try:
        fs = Company(t).get_filings(form="4", filing_date=f"{DESDE}:{HOY}")
        n, compras, fallas = 0, [], 0
        for x in list(fs)[:80]:
            n += 1
            try:
                d = x.obj().common_stock_purchases
                if d is not None and len(d):
                    d = d.assign(_v=d["Shares"].astype(float) * d["Price"].astype(float))
                    for f_, v in d.groupby(d["Date"].astype(str))["_v"].sum().items():
                        if v >= 100_000:
                            compras.append((f_[:10], round(float(v))))
            except Exception:
                fallas += 1
        r.update(edgar=sorted(set(compras)), leidos=n, total=len(fs), sin_leer=fallas)
    except Exception as ex:
        r["edgar_falla"] = err(ex)
    return r


res = {"fecha": HOY.isoformat(), "version": edgar.__version__, "balances": {}, "directivos": {}, "segundos": {}}
cik = FU._ciks()
for t in CONTROL + AFUERA:
    r = {}
    c = cik.get(t)
    for nom, fn in (("mesa", lambda: FU.base_sec(c)), ("crudo", lambda: crudo(c)), ("edgar", lambda: con_edgar(t))):
        t0 = time.time()
        try:
            r[nom] = fn() if c else None
        except Exception as ex:
            r[nom + "_falla"] = err(ex)
        res["segundos"][nom] = round(res["segundos"].get(nom, 0) + time.time() - t0, 1)
        time.sleep(0.25)
    res["balances"][t] = r
try:  # XOM con su número anterior (Exxon Mobil Corp, 34088)
    res["xom_numero_viejo"] = {"mesa": FU.base_sec("0000034088"), "crudo": crudo("0000034088")}
except Exception as ex:
    res["xom_numero_viejo"] = err(ex)
t0 = time.time()
for t in DIRECTIVOS:
    res["directivos"][t] = directivos(t)
# control: ¿la página de OpenInsider sigue contestando? (si falla, hoy la mesa devuelve lista vacía sin avisar)
res["openinsider_mercado_30d"] = len(compras_insiders("", 30, 100_000))
res["segundos"]["directivos"] = round(time.time() - t0, 1)
json.dump(res, open("resultado_edgartools.json", "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res["segundos"]))
