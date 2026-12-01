"""01/12: ¿quién subió el stop de BYMA a 202,88? Solo lectura; imprime solo BYMA (hora del guardado y decisión)."""
from datetime import datetime, timezone, timedelta
from mesa.nucleo.almacen import almacen_por_defecto
TK = "BYMA"
a = almacen_por_defecto()
pos = next((c for c in (a.get("usuario/cartera") or []) if str(c.get("ticker", "")).upper() == TK), None)
if not pos:
    print("::notice::no está en cartera")
else:
    for al in pos.get("alertas") or []:
        hora = ""
        if str(al.get("id", "")).startswith("stop-"):
            try:
                ms = int(al["id"][5:], 36)
                hora = datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=-3))).strftime("%d/%m %H:%M:%S ART")
            except Exception:
                pass
        print(f"::notice::alerta tipo={al.get('tipo')} nivel={al.get('nivel')} creada={al.get('creada')} guardada={hora} nota={al.get('nota')}")
    print(f"::notice::propuesta_id={pos.get('propuesta_id')} vence={pos.get('vence')} objetivo={pos.get('objetivo_idea')}")
dec = (a.get("usuario/decisiones_cartera") or {}).get(TK)
print(f"::notice::decision={dec}")
seg = ((a.get("ui/estado") or {}).get("seguimiento_cartera") or {}).get(TK) or {}
print(f"::notice::seg sugerida={seg.get('sugerida')} titular={seg.get('titular')} por_que={str(seg.get('por_que'))[:300]}")
print(f"::notice::avisados={(a.get('cartera/avisados') or {}).get(TK)} disparadas={[d for d in (a.get('alertas/disparadas') or []) if TK in str(d)][:5]}")
