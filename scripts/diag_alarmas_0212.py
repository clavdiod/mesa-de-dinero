"""Diagnóstico 02/12: de dónde salen las alarmas de PAMP, EDN e IREN (solo lectura)."""
import json

from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
est = a.get("ui/estado") or {}
for tk in ("PAMP", "EDN", "IREN", "GGAL", "TGSU2"):
    c = next((x for x in cart if str(x.get("ticker")).upper() == tk), {})
    sin = {k: v for k, v in c.items() if k not in ("alertas",)}
    print(f"::notice title={tk} cartera::" + json.dumps(sin, ensure_ascii=False)[:1500])
    for al in c.get("alertas") or []:
        print(f"::notice title={tk} alerta::" + json.dumps(al, ensure_ascii=False)[:600])
    seg = (est.get("seguimiento_cartera") or {}).get(tk)
    print(f"::notice title={tk} seg::" + json.dumps(seg, ensure_ascii=False)[:2500])
    print(f"::notice title={tk} precio::" + json.dumps((est.get("precios") or {}).get(tk), ensure_ascii=False)[:600])
