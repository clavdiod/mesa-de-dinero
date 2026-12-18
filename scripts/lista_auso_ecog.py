"""18/12: AUSO y ECOG a Mi lista (Clau: "quizás nos sorprendan"). Ninguna estaba en los debates de la mesa.
ECOG ($2.479): top pick de IOL (10/12: P/E 4,1, sin deuda), pero ya rebotó 33% desde el piso de 1.861 (25/11) y es la
controlante de Gas Cuyana (mismo tema que DGCU2). Entrada en retroceso a la zona 2.350-2.400 (consolidación 10-17/12);
abajo de 2.250 el rebote se rompió.
AUSO ($2.745): +50% en un mes desde 1.835 (20/11); concesión vence 2030, juicio de lesividad abierto, poco volumen.
Revisar si vuelve a la zona de ruptura 2.440-2.475; abajo de 2.300 el rebote se rompió.
Al sonar, la mesa corre la ficha en frío. Solo imprime AUSO/ECOG (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
lista = a.get("usuario/lista") or []
NUEVAS = {
    "ECOG": {"ticker": "ECOG", "agregado": "2026-12-18", "precio": 2479.0,
             "nota": "Top pick de IOL (barata, sin deuda) pero ya rebotó 33% desde 1.861. Mismo tema que DGCU2 (Gas Cuyana es de ECOG). "
                     "Entrar en retroceso a 2.350-2.400; abajo de 2.250 no.",
             "alertas": [
                 {"id": "ecog-entrada-1812", "tipo": "baja", "nivel": 2400.0, "creada": "2026-12-18",
                  "nota": "ECOG volvió a la zona de 2.350-2.400 (consolidación del 10 al 17/12): revisemos entrar, alarma de venta cerca de 2.250."},
                 {"id": "ecog-rompe-1812", "tipo": "baja", "nivel": 2250.0, "creada": "2026-12-18",
                  "nota": "ECOG perforó 2.250: el rebote desde 1.861 se rompió, no es momento de entrar."}]},
    "AUSO": {"ticker": "AUSO", "agregado": "2026-12-18", "precio": 2745.0,
             "nota": "Subió 50% en un mes (1.835 → 2.745). Concesión vence 2030 y sigue el juicio de lesividad; poco volumen. "
                     "Apuesta a tarifa/fallo: revisar en retroceso a 2.440-2.475.",
             "alertas": [
                 {"id": "auso-entrada-1812", "tipo": "baja", "nivel": 2475.0, "creada": "2026-12-18",
                  "nota": "AUSO volvió a la zona de ruptura 2.440-2.475: revisemos si sostiene para entrar, alarma de venta debajo de 2.300."},
                 {"id": "auso-rompe-1812", "tipo": "baja", "nivel": 2300.0, "creada": "2026-12-18",
                  "nota": "AUSO perforó 2.300: el rebote se rompió, no es momento de entrar."}]},
}
lista = [x for x in lista if str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() not in NUEVAS]
lista.extend(NUEVAS.values())
a.put("usuario/lista", lista)
print("::notice::ECOG (baja 2.400 / 2.250) y AUSO (baja 2.475 / 2.300) en Mi lista")
