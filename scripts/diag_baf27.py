"""Diagnóstico 30/11: de dónde salen los flujos de BAF27, TTD26 y T661O (solo datos públicos del papel, cada 100 nominales)."""
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import cobros, eventos, bymaeduca

a = almacen_por_defecto()
by = bymaeduca.flujos_guardados(a)
yb = eventos.flujos_bonos(a)
ons = a.get("usuario/ons") or {}
cf = a.get("cobros/flujos") or {}
for tk in ("BAF27", "TTD26", "T661O"):
    b = by.get(tk) or {}
    print(f"::notice::{tk} BYMA: " + str({k: b.get(k) for k in ("emisor", "descripcion", "tipo", "moneda", "vence", "frecuencia", "valor_tecnico", "paridad", "grupo", "base")})
          + " flujos " + str(b.get("flujos"))[:1500])
    print(f"::notice::{tk} en flujos_bonos={tk in yb} · usuario/ons={str(ons.get(tk))[:600]} · cobros/flujos fuente={ (cf.get(tk) or {}).get('fuente')} {str((cf.get(tk) or {}).get('flujos'))[:800]}")
    m = cobros.flujos_mae(tk)
    print(f"::notice::{tk} MAE: " + (str({k: m.get(k) for k in ('especie', 'moneda', 'descripcion')}) + " " + str(m.get('flujos'))[:2000] if m else "sin datos"))
