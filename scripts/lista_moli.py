"""18/12: MOLI a Mi lista. La mesa dijo ENTRAR el 16/12 13:10 a $2.380 (compra grande con 5x volumen, tras comprar Mumm,
sexta compra de 2026); el aviso no le llegó a Clau (la app estaba cortada y salió solo por ntfy). Hoy $2.560, +27% en
4 ruedas, pegada al techo 2.675 / 2.700-2.850 de septiembre, con volumen en baja: no perseguir.
Alarmas: baja 2.450 (vuelve a la zona de ruptura: revisar entrar) y sube 2.720 (pasa el techo: revisar si con volumen).
Abajo de 2.250 la ruptura se habría roto. Solo imprime MOLI (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
lista = [x for x in (a.get("usuario/lista") or []) if str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() != "MOLI"]
lista.append({"ticker": "MOLI", "agregado": "2026-12-18", "precio": 2560.0,
              "nota": "La mesa dijo entrar el 16/12 a $2.380 (compra grande tras comprar Mumm). Ya subió 27% en 4 ruedas y está en el techo: "
                      "entrar si vuelve a 2.400-2.450 o si pasa 2.700 con volumen; alarma de venta cerca de 2.250.",
              "alertas": [
                  {"id": "moli-entrada-1812", "tipo": "baja", "nivel": 2450.0, "creada": "2026-12-18",
                   "nota": "MOLI volvió a 2.450, la zona donde rompió el 16/12: revisemos entrar, alarma de venta cerca de 2.250."},
                  {"id": "moli-techo-1812", "tipo": "sube", "nivel": 2720.0, "creada": "2026-12-18",
                   "nota": "MOLI pasó el techo de 2.700: si es con volumen la suba sigue, revisemos entrar."}]})
a.put("usuario/lista", lista)
print("::notice::MOLI en Mi lista con alarmas baja 2.450 y sube 2.720")
