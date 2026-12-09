"""09/12: IRSA a Mi lista. El radar de compras grandes la marcó a las 13:20 (2,6x volumen, +3,6%, $2.015) y la revisión
en frío dijo no entrar (pegada al piso de 2.002). Clau la quiere seguir. Ojo: de la "caída de 23% en 3 meses" unos 10 puntos
son el dividendo en efectivo (10,8%, cortó el 26/10); la baja real es ~12%. Balance 1T FY27 (30/09): pérdida chica por
revaluación de propiedades, EBITDA de renta -2%, ventas de shoppings -6,1% reales, oficinas 96,9% ocupadas.
Alarmas: sube de 2.100 (rompe los máximos de 2.085-2.090 de fines de noviembre: la compra se confirma) y baja de 1.820
(perfora el mínimo del 03/12, 1.830: el piso se rompió, no entrar). Al sonar, la mesa corre la ficha en frío.
Solo imprime IRSA (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
lista = a.get("usuario/lista") or []
lista = [x for x in lista if str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() != "IRSA"]
lista.append({"ticker": "IRSA", "agregado": "2026-12-09", "precio": 2015.0,
              "nota": "Compra grande 09/12 13:20 a $2.015 tras caer (la mitad de la caída fue el dividendo de 10,8% del 26/10). "
                      "La mesa dijo no entrar pegada al piso de 2.002: esperar que confirme arriba de 2.100, stop debajo de 1.830.",
              "alertas": [
                  {"id": "irsa-sube-0912", "tipo": "sube", "nivel": 2100.0, "creada": "2026-12-09",
                   "nota": "IRSA rompe 2.100 (máximos de fines de noviembre): la compra grande se confirma, revisemos entrar con stop debajo de 1.830."},
                  {"id": "irsa-baja-0912", "tipo": "baja", "nivel": 1820.0, "creada": "2026-12-09",
                   "nota": "IRSA perfora el mínimo de 1.830 del 03/12: el piso se rompió, no es momento de entrar."}]})
a.put("usuario/lista", lista)
print("::notice::IRSA en Mi lista con alarmas sube 2.100 y baja 1.820")
