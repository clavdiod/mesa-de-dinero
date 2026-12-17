"""17/12 (Clau, compras en pérdida): marca `vender_en` (VENDER directo una vez) en NVDA, IBIT, IREN y BABA:
sube = precio de compra (recupera), baja = piso del plan. Solo imprime ticker y si quedó marcada (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto

MARCAS = {"NVDA": (10780.0, 8092.5), "IBIT": (5145.0, 3858.75), "IREN": (2265.0, 1699.5), "BABA": (17100.0, 12832.5)}
MOTIVO = "17/12: Clau decide salir al recuperar la compra (mesa en contra o papel de los más débiles; ver hilo de compras en pérdida)."
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
for c in cart:
    tk = str(c.get("ticker", "")).upper()
    if tk in MARCAS:
        sube, baja = MARCAS[tk]
        c["vender_en"] = {"sube": sube, "baja": baja, "desde": "2026-12-17", "motivo": MOTIVO}
        c["plazo_motivo"] = (c.get("plazo_motivo") or "") + f"; 17/12: Clau decide salir al recuperar (VENDER a {sube:g} o si cae a {baja:g})"
a.put("usuario/cartera", cart)
ok = {str(c.get("ticker", "")).upper() for c in (a.get("usuario/cartera") or []) if c.get("vender_en")}
for tk in MARCAS:
    print(f"::notice::{tk} marcada: {'sí' if tk in ok else 'NO'}")
