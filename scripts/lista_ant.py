"""18/12: ANT (CEDEAR de Anthropic) a Mi lista. Clau: "si baja de 94 [dólares en Nasdaq] y equivalentes en pesos me avisás"
(tuit de WolfTrading: corrección hacia US$94 tras 5 ondas). Equivalencia tomada a las 14:18: Nasdaq ~US$143,18,
ANTD US$10,12 (14,15 a 1) y ANT $16.720 (dólar implícito ~$1.652). US$94 → ANTD ~6,64 → ANT ~$10.980.
Si el dólar se mueve, el nivel en pesos se corre: la nota lo dice. Solo imprime ANT (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
lista = [x for x in (a.get("usuario/lista") or []) if str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() != "ANT"]
lista.append({"ticker": "ANT", "agregado": "2026-12-18", "precio": 16720.0,
              "nota": "Anthropic. Esperar baja a US$94 en Nasdaq (≈ $10.980 el CEDEAR con dólar ~$1.652; ≈ US$6,64 ANTD). "
                      "Riesgos: entrada al Nasdaq-100 el 21/12 y desbloqueos 5/1, 19/1 y 2/2. Tema IA ya cargado en la cartera.",
              "alertas": [
                  {"id": "ant-94-1812", "tipo": "baja", "nivel": 10980.0, "creada": "2026-12-18",
                   "nota": "ANT llegó a ≈ $10.980, el equivalente a US$94 en Nasdaq (con dólar ~$1.652; si el dólar cambió, revisá el precio en dólares): revisemos entrar."}]})
a.put("usuario/lista", lista)
print("::notice::ANT en Mi lista con alarma baja $10.980 (US$94)")
