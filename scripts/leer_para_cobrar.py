"""Solo lectura: muestra la lista 'Para cobrar' ya guardada (datos de mercado). No imprime nada de la cartera."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
r = almacen_por_defecto().get("renta_fija/propuestas") or {}
print("JSON cab " + json.dumps({k: r.get(k) for k in ("fecha", "liquida", "analizados", "aptos")}))
CAMPOS = ("ticker", "descripcion", "emisor", "precio", "compra", "spread_pct", "tir", "duration", "vence", "frecuencia", "tasa", "tasa_txt", "ley", "sector",
          "lamina_minima", "parecidas", "fuente", "cronograma")
for g in ("ons", "soberanos", "pesos"):
    for x in r.get(g) or []:
        print(f"JSON {g} " + json.dumps({k: x.get(k) for k in CAMPOS}, ensure_ascii=False))
for x in r.get("lecaps") or []:
    print("JSON lecap " + json.dumps(x, ensure_ascii=False))
print("JSON vistos " + json.dumps(r.get("pesos_vistos"), ensure_ascii=False))
