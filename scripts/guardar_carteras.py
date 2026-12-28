"""Guarda la foto semanal de las carteras de los fondos comunes (28/12). Ver mesa/datos/carteras_fondos.py. Sin IOL, sin IA y sin secretos.
Uso: PYTHONPATH=. python scripts/guardar_carteras.py CARPETA
Deja carteras/AAAA-MM-DD.csv.gz (nunca pisa una foto), indice.json e INFORME.md. Si los datos vienen incompletos no guarda nada y termina con error."""
import json
import sys
from pathlib import Path

from mesa.datos import carteras_fondos as C
from mesa.datos import gratis
from mesa.nucleo.reloj import ahora


def informe(indice: list[dict], cmp: dict | None) -> str:
    u = indice[-1]
    out = ["# Carteras de los fondos comunes", "", "Solo información: no vota ni propone. Datos públicos de la CNV, por ArgentinaDatos.", "",
           f"- Última foto: {u['fecha']}, con {u['fondos']} fondos, {u['con_cartera']} con cartera y {u['activos']} activos distintos.",
           f"- Fotos guardadas: {len(indice)}, desde {indice[0]['fecha']}.", ""]
    if not cmp:
        return "\n".join(out + ["Es la primera foto: con la próxima se empieza a ver qué compran y qué venden.", ""])
    out += [f"## Cambios desde el {indice[-2]['fecha']}", "", f"{cmp['fondos']} fondos comparados; {cmp['sin_cambios']} tienen la cartera idéntica (puede que todavía no la hayan actualizado).", "",
            "Millones de pesos, estimado. El precio se descuenta con lo que se movió el papel en la mayoría de los fondos. La fuente solo muestra las tenencias principales.", ""]
    for t, xs in (("Lo que más compraron", [x for x in cmp["activos"] if x["neto"] > 0][:15]), ("Lo que más vendieron", [x for x in cmp["activos"][::-1] if x["neto"] < 0][:15])):
        out += [f"### {t}", "", "| Activo | Neto | Tienen hoy | Fondos | Aparece en | Desaparece de |", "|---|---|---|---|---|---|"]
        out += [f"| {x['activo'].replace('|', '/')} | {x['neto']:,.0f} | {x['tenencia']:,.0f} | {x['en_comun']} | {x['aparecen']} | {x['desaparecen']} |".replace(",", ".") for x in xs] + [""]
    return "\n".join(out)


def main(carpeta: str) -> int:
    base = Path(carpeta)
    dir_ = base / "carteras"
    dir_.mkdir(parents=True, exist_ok=True)
    hoy = ahora().date().isoformat()
    destino, p_ind = dir_ / f"{hoy}.csv.gz", base / "indice.json"
    if destino.exists():
        print(f"La foto del {hoy} ya está guardada: no se pisa")
        return 0
    indice = json.loads(p_ind.read_text(encoding="utf-8")) if p_ind.exists() else []
    antes = C.de_bytes((dir_ / f"{indice[-1]['fecha']}.csv.gz").read_bytes()) if indice else None
    fs = C.filas(gratis._json(C.URL))
    try:
        cu = C.controlar(fs, antes)
    except C.DatosIncompletos as e:
        print(f"::error::Carteras de fondos: no se guardó nada: {e}")
        return 1
    serie = gratis.ccl_historico()
    if not serie:
        print("::error::Carteras de fondos: sin dólar CCL no se pueden comparar los fondos en dólares; no se guardó nada")
        return 1
    ccl = serie[max(serie)]
    indice.append({"fecha": hoy, "ccl": ccl, **cu})
    cmp = C.comparar(antes, fs, indice[-2]["ccl"], ccl) if antes else None
    destino.write_bytes(C.a_bytes(fs))
    p_ind.write_text(json.dumps(indice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (base / "INFORME.md").write_text(informe(indice, cmp), encoding="utf-8")
    print(f"Guardado {destino.name}: {cu}, {destino.stat().st_size // 1024} KB, CCL {ccl}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
