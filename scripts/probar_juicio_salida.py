"""05/12: prueba en seco del juicio de salida diario con la cartera real. Solo imprime cuántos papeles reciben cada
juicio (el log es público: ni tickers ni precios)."""
from collections import Counter
from mesa.cierre import manana
inf = manana(simular=True) or {}
c = Counter(x["juicio"] for x in inf.get("juicios") or [])
print(f"::notice::papeles con juicio de salida: {sum(c.values())} · " + ", ".join(f"{k} {v}" for k, v in c.items()))
print(f"::notice::líneas con 🚪: {sum('🚪' in l for l in inf.get('lineas') or [])} · con 📜: {sum('📜' in l for l in inf.get('lineas') or [])}")
