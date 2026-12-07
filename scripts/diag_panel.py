"""07/12: ¿el buscador encuentra el precio? Revisa ui/panel contra cartera y lista (solo cantidades, el log es público)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
p = a.get("ui/panel") or {}
tit = p.get("titulos") or {}
print(f"::notice::panel fecha={p.get('fecha')} hora={p.get('hora')} titulos={len(tit)} ejemplo={sorted(tit)[:8]}")
for nom in ("usuario/cartera", "usuario/lista"):
    xs = [str(x.get("ticker", "")).upper() for x in (a.get(nom) or [])]
    est = sum(1 for t in xs if t in tit)
    print(f"::notice::{nom}: {len(xs)} papeles, {est} con precio en el panel")
for t in ("YPFD", "GGAL", "NVDA", "AL30", "VIST"):
    print(f"::notice::{t} en panel: {t in tit} {tit.get(t)}")
