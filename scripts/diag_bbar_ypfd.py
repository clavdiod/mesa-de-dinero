"""Diagnóstico de las compras de BBAR e YPFD (03/12): qué dijo la mesa al recomendarlas y qué pasó después.
Solo imprime lo de esos dos papeles (los logs son públicos)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto

TKS = ("BBAR", "YPFD")
a = almacen_por_defecto()
out = []


def tiene(x):
    s = json.dumps(x, ensure_ascii=False, default=str)
    return any(t in s for t in TKS)


def p(tag, x, n=6000):
    out.append(f"{tag}: " + json.dumps(x, ensure_ascii=False, default=str)[:n])


for x in a.get("usuario/cartera") or []:
    if str(x.get("ticker", "")).upper() in TKS:
        p(f"CARTERA {x.get('ticker')}", x)
for k in ("usuario/operaciones", "usuario/decisiones", "usuario/decisiones_cartera", "usuario/feedback_avisos", "usuario/lista"):
    v = a.get(k)
    items = v if isinstance(v, list) else (list(v.items()) if isinstance(v, dict) else [])
    for x in items:
        if tiene(x):
            p(k, x, 2500)
for x in a.get("registro/propuestas") or []:
    if str(x.get("ticker", "")).upper() in TKS:
        p("PROPUESTA", x, 5000)
for k in ("ui/debates", "cartera/revision_manana", "cartera/veredicto_dia", "cartera/hoy", "papel/compras_grandes", "revision/frio", "cartera/foto"):
    v = a.get(k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            if tiene({kk: vv}):
                p(f"{k}[{kk}]", vv, 5000)
    elif isinstance(v, list):
        for x in v:
            if tiene(x):
                p(k, x, 4000)
try:
    claves = a.listar("")
    out.append("CLAVES: " + ",".join(c for c in claves if not c.startswith(("cache/", "vigia/")))[:8000])
    for c in claves:
        if any(t in c for t in TKS) and not c.startswith("cache/"):
            p(f"KEY {c}", a.get(c), 4000)
except Exception as e:  # noqa
    out.append(f"listar falló: {e}")
for tk in TKS:
    c = (a.get(f"cache/lote/{tk[0]}") or {}).get(tk) or a.get(f"cache/diario/{tk}") or []
    out.append(f"HIST {tk} n={len(c)} " + ",".join(f"{v.get('fecha')}:{v.get('cierre')}" for v in c[-45:]))
texto = " ##### ".join(out).replace("\n", " ")
for i in range(0, len(texto), 15000):
    print("::notice::" + texto[i:i + 15000])
