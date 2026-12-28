"""28/12: diagnóstico de huecos con corte de dividendo. NO escribe, sin IOL. Los logs son públicos: solo datos de mercado."""
import json, statistics as st, time
from datetime import date, datetime, timezone
from mesa.datos import byma
from mesa.datos.gratis import _S
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import es_dia_habil
from datetime import timedelta
T = ("ACWI BAC DD EFA EWJ EWY FXI GDX IEMG IEUR IGPT IVE KB NMR PCAR PM PSQ SBS SH URBN VEA VOD XLB XLP XLRE XLU "
     "E HPQ KMB MOLA MOS PBR PEP SPXL TSM UNH XP MFG PBI").split()
a = almacen_por_defecto()
H = [d.isoformat() for d in (date(2026, 11, 12) + timedelta(days=i) for i in range(47)) if es_dia_habil(d, a)]
C = ("apertura", "maximo", "minimo", "cierre")
for tk in T:
    velas = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    por = {v["fecha"]: v for v in velas}
    cr = {r["fecha"]: r for r in byma.historial(tk, date(2026, 11, 10), date(2026, 12, 28))}
    div = []
    try:
        r = _S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}", params={"range": "3mo", "interval": "1d", "events": "div,splits"},
                   headers={"User-Agent": "Mozilla/5.0"}, timeout=20).json()["chart"]["result"][0]
        px = {datetime.fromtimestamp(t, timezone.utc).date().isoformat(): c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"])}
        for x in ((r.get("events") or {}).get("dividends") or {}).values():
            f = datetime.fromtimestamp(x["date"], timezone.utc).date().isoformat()
            ant = [px[k] for k in sorted(px) if k < f and px[k]]
            div.append([f, x["amount"], round(x["amount"] / ant[-1], 5) if ant else None])
        if (r.get("events") or {}).get("splits"): div.append(["SPLIT"])
    except Exception as ex:
        div = [type(ex).__name__]
    print("D|" + json.dumps({"t": tk, "div": div, "n": len(cr)}))
    for f in H:
        v, x = por.get(f), cr.get(f)
        k = [round(v[c] / x[c], 5) for c in C] if v and x and v.get("volumen") and all(x[c] and v.get(c) for c in C) else None
        print("K|" + json.dumps({"t": tk, "f": f, "k": k, "med": round(st.median(k), 5) if k else None, "b": [x[c] for c in C] + [x["volumen"]] if x else None, "hay": bool(v), "fu": v.get("fuente") if v else None}))
    time.sleep(0.3)
