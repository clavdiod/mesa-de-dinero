"""26/12: aplica (o deshace) una reparación de ruedas ya revisada (config/reparacion_ruedas_*.json).
Solo toca una rueda si lo guardado sigue igual a lo que se revisó; si algo cambió en el medio, la saltea. Correrla dos veces no hace daño.
Antes de escribir guarda las velas originales de esas ruedas en la clave cache/respaldo_ruedas/<nombre>."""
from __future__ import annotations

CAMPOS = ("apertura", "maximo", "minimo", "cierre", "volumen")


def _igual(v: dict | None, r: list | None) -> bool:
    if v is None or r is None:
        return v is None and r is None
    return all(abs((v.get(c) or 0) - (x or 0)) <= 1e-6 * max(1.0, abs(x or 0)) for c, x in zip(CAMPOS, r))


def _poner(cache, t: str, f: str, vela: dict | None) -> None:
    velas = [v for v in cache.velas(t) if v["fecha"] != f] + ([vela] if vela else [])
    velas.sort(key=lambda v: v["fecha"])
    cache._mem[t] = velas
    cache._sucio.add(t)
    cache.indice[t] = {**(cache.indice.get(t) or {}), "desde": velas[0]["fecha"], "hasta": velas[-1]["fecha"], "ruedas": len(velas)}


def aplicar(cache, plan: dict, nombre: str) -> dict:
    clave = f"cache/respaldo_ruedas/{nombre}"
    respaldo = dict(cache.almacen.get(clave) or {})
    cambios, salteadas = [], 0
    for r in plan["ruedas"]:
        t, f = r["t"], r["f"]
        velas = cache.velas(t)
        actual = next((v for v in velas if v["fecha"] == f), None)
        if not velas or not _igual(actual, r["de"]):
            salteadas += 1
            continue
        respaldo[f"{t}|{f}"] = {"era": actual, "quedo": r["a"]}
        cambios.append((t, f, {"fecha": f, **dict(zip(CAMPOS, r["a"])), "fuente": r.get("fuente", "byma")} if r["a"] else None))
    if cambios:
        cache.almacen.put(clave, respaldo)  # primero el respaldo: si algo falla después, se puede volver
        for t, f, vela in cambios:
            _poner(cache, t, f, vela)
        cache.guardar()
    return {"cambiadas": len(cambios), "salteadas": salteadas}


def deshacer(cache, nombre: str) -> dict:
    respaldo = cache.almacen.get(f"cache/respaldo_ruedas/{nombre}") or {}
    n = salteadas = 0
    for k, x in respaldo.items():
        t, f = k.split("|")
        actual = next((v for v in cache.velas(t) if v["fecha"] == f), None)
        if not _igual(actual, x["quedo"]):
            salteadas += 1
            continue
        _poner(cache, t, f, x["era"])
        n += 1
    cache.guardar()
    return {"vueltas_atras": n, "salteadas": salteadas}
