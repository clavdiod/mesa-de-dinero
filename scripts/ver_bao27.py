"""Diagnóstico del cronograma de BAO27 (y otros bonos en pesos de tasa variable): qué dice cada fuente."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import bymaeduca, cobros

TK = ("BAO27",)
a = almacen_por_defecto()
by = ((a.get("bymaeduca/flujos") or {}).get("titulos") or {})
for t in TK:
    print("::notice::BYMA guardado " + t + ": " + json.dumps(by.get(t), ensure_ascii=False)[:3000])
    print("::notice::cobros/flujos " + t + ": " + json.dumps((a.get("cobros/flujos") or {}).get(t), ensure_ascii=False)[:3000])
    print("::notice::MAE " + t + ": " + json.dumps(cobros.flujos_mae(t), ensure_ascii=False)[:3000])
rf = a.get("renta_fija/propuestas") or {}
for x in rf.get("pesos") or []:
    print("::notice::propuesta " + json.dumps({k: x.get(k) for k in ("ticker", "descripcion", "tasa", "frecuencia", "cronograma", "tir")}, ensure_ascii=False)[:3000])
d = bymaeduca.descargar()
if d:
    for seg in ("tp", "on"):
        b = d.get(seg) or {}
        print(f"::notice::BYMA {seg} columnas: " + json.dumps(b.get("cols") or list((b.get("rows") or [{}])[0].keys()), ensure_ascii=False)[:2000])
        for r in b.get("rows") or []:
            if r.get("tk") in TK or "TAMAR" in json.dumps(r).upper() and r.get("tk", "").startswith("BA"):
                print(f"::notice::BYMA crudo {r.get('tk')}: " + json.dumps(r, ensure_ascii=False)[:3500])
    print("::notice::claves top: " + ", ".join(d.keys()))
