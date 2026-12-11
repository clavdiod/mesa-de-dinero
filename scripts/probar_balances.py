"""01/12: prueba del analista de balances con empresas públicas cualquiera (no la cartera: el log es público)."""
from datetime import date

from mesa.agentes import balances as bl

for sym in ("AAPL", "MSFT", "YPF", "PAM", "BMA"):
    d = bl.bajar(sym)
    if d is None:
        print(f"::notice::{sym}: no se pudo leer")
        continue
    r = bl.analizar(d, date.today())
    print(f"::notice::{sym}: {len(d.get('sorpresas') or [])} sorpresas, {len(d.get('trimestres') or [])} trimestres. {r and r.get('frase')}")
