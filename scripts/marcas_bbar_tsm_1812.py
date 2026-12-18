"""18/12 (Clau: "analizalo vos, para eso están los analistas"): BBAR recuperó la compra (+1,6%) -> se mantiene pero no se
deja volver a pérdida (vender_en baja 5.697, como NBIS). TSM -2,2% con la mesa en contra y exceso de chips -> vender al
recuperar la compra (vender_en sube 71.000, baja = alarma del plan). Al llegar, la mesa analiza y solo vende si lo confirma
(PR #77). Solo imprime ticker y si quedó marcada (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
for c in cart:
    tk = str(c.get("ticker", "")).upper()
    if tk == "BBAR":
        c["vender_en"] = {"baja": 5697.0, "desde": "2026-12-18",
                          "motivo": "18/12: ya recuperó la compra (+1,6%): se mantiene, pero no se deja volver a pérdida."}
    elif tk == "TSM":
        piso = 53287.5  # alarma de venta del plan (stop-TSM-3011)
        c["vender_en"] = {"sube": 71000.0, **({"baja": piso} if piso else {}), "desde": "2026-12-18",
                          "motivo": "18/12: la mesa pasó a estar en contra (de los CEDEARs más débiles) y hay exceso de chips: salir al recuperar la compra."}
a.put("usuario/cartera", cart)
ok = {str(c.get("ticker", "")).upper() for c in (a.get("usuario/cartera") or []) if c.get("vender_en")}
for tk in ("BBAR", "TSM"):
    print(f"::notice::{tk} marcada: {'sí' if tk in ok else 'NO'}")
