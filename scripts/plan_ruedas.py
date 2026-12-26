"""26/12: PLAN de reparación de ruedas corridas y faltantes. NO escribe en la base (solo anota el consumo de IOL).
Fuente: data912 (gratis) si coincide con las ruedas sanas guardadas; si no, IOL (1 consulta por papel, tope TOPE).
Los logs son públicos: solo imprime precios y volúmenes de mercado."""
import json
import statistics as st
from datetime import date, timedelta

from mesa.datos.consumo import Consumo
from mesa.datos.gratis import data912_historial
from mesa.datos.iol import IOL
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import es_dia_habil

DESDE, HASTA, TOPE = date(2026, 11, 12), date(2026, 12, 24), 420
a = almacen_por_defecto()
con = Consumo(a)
iol = IOL(con, almacen=a)
antes = con.total
print(f"::notice::consumo IOL del mes antes: {antes} de {con.tope}")
habiles = [d.isoformat() for d in (DESDE + timedelta(days=i) for i in range((HASTA - DESDE).days + 1)) if es_dia_habil(d, a)]
CAMPOS = ("apertura", "maximo", "minimo", "cierre", "volumen")


def escala(filas, sanas):
    """Mediana de guardado/fuente en ruedas sanas y cuántas hay: 1,00 = misma escala."""
    r = [sanas[f]["cierre"] / x["cierre"] for f, x in filas.items() if f in sanas and x.get("cierre")]
    return (st.median(r), st.median(abs(x - 1) for x in r), len(r)) if len(r) >= 4 else (0, 9, len(r))


cuenta, fallas = {}, 0
for tk in sorted(a.get("cache/indice") or {}):
    velas = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or []
    fu = {v.get("fuente") for v in velas}
    grupo = "cedears" if "eeuu_x_ccl" in fu else "bonos" if "mae" in fu else "stocks"
    por = {v["fecha"]: v for v in velas}
    vivo = next((v["fecha"] for v in velas if v.get("volumen") and v["fecha"] >= "2026-10-20"), None)
    if not vivo:
        cuenta["sin ruedas vivas"] = cuenta.get("sin ruedas vivas", 0) + 1
        continue
    malas = [f for f in habiles if f in por and f > vivo and not por[f].get("volumen")]
    faltan = [f for f in habiles if f not in por and f > vivo]
    if not malas and not faltan:
        continue
    if grupo == "bonos":
        print(f"BONO {tk} malas {malas} faltan {faltan}")
        continue
    sanas = {f: v for f, v in por.items() if f >= DESDE.isoformat() and v.get("volumen")}
    pend, fuentes = set(malas + faltan), []
    for nom in ("data912", "iol"):
        if not pend:
            break
        try:
            if nom == "data912":
                filas = data912_historial(grupo, tk)
            elif fallas >= 5 or con.total - antes >= TOPE:
                filas = []
            else:
                filas = iol.historial(tk, DESDE, HASTA)
        except Exception as ex:
            print(f"FALLA {tk} {nom} {type(ex).__name__}")
            fallas += nom == "iol"
            continue
        filas = {x["fecha"]: x for x in filas if DESDE.isoformat() <= x["fecha"] <= HASTA.isoformat() and x.get("cierre")}
        k, dif, n = escala(filas, sanas)
        print(f"FUENTE {tk} {nom} filas {len(filas)} escala {k:.3f} dif {dif:.4f} n {n}")
        if not (0.98 <= k <= 1.02 and dif <= 0.01):
            continue
        for f in sorted(pend):
            x = filas.get(f)
            if x and x.get("volumen"):
                viejo = por.get(f)
                print("FIX|" + json.dumps({"t": tk, "f": f, "de": [viejo.get(c) for c in CAMPOS] if viejo else None,
                                             "a": [x.get(c) for c in CAMPOS], "fuente": nom}))
                pend.discard(f)
    for f in sorted(pend):
        print("SIN|" + json.dumps({"t": tk, "f": f, "habia": f in por}))
con.guardar()
print(f"::notice::consultas IOL usadas en el plan: {con.total - antes}. Total del mes: {con.total} de {con.tope}")
