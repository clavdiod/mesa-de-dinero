"""Revisión de la regla de prima de CEDEARs (22/12/2026): ¿bajar el límite ahorró plata o hizo perder compras? Solo lectura.
OJO: los logs del repo son públicos: no imprime decisiones, cantidades ni montos."""
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto

DESDE = "2026-12-22"


def fila(p: dict, ultimo: float | None) -> dict:
    a, pl, s = p.get("arbitraje") or {}, p.get("plan") or {}, p.get("seguimiento") or {}
    orig, ent, estado = a.get("entrada_original"), pl.get("entrada"), s.get("estado")
    out = {"ticker": p.get("ticker"), "fecha": p.get("fecha"), "prima": a.get("prima_pct"), "ajustado": bool(a.get("ajustado")),
           "original": orig, "limite": ent, "estado": estado, "entro": bool(s.get("fecha_entrada")), "r_neto": s.get("r_neto")}
    if ultimo and ent:
        out["con_regla_pct"] = round((ultimo / ent - 1) * 100, 1) if out["entro"] else 0.0
        out["sin_regla_pct"] = round((ultimo / (orig or ent) - 1) * 100, 1)  # supone que al límite original se compraba
    return out


def main() -> None:
    a = almacen_por_defecto()
    cache = CacheHistorico(a)
    filas = []
    for p in a.get("registro/propuestas") or []:
        if p.get("fecha", "") >= DESDE and p.get("arbitraje"):
            v = cache.velas(p["ticker"])
            filas.append(fila(p, v[-1]["cierre"] if v else None))
    aj = [f for f in filas if f["ajustado"]]
    print(f"::notice::PRIMA {len(filas)} propuestas de CEDEARs; sin dato {sum(f['prima'] is None for f in filas)}; "
          f"ajustadas {len(aj)}; de esas entraron {sum(f['entro'] for f in aj)}")
    for f in filas:
        print(f"::notice::PRIMA {f}")


if __name__ == "__main__":
    main()
