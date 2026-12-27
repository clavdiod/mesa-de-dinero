"""Arma MEMORIA_NO_FUNCIONARON.md a partir de config/no_funcionaron.yaml. Con palabras, busca: python scripts/armar_memoria.py volumen"""
import sys
import unicodedata
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
CAMPOS = ("fecha", "tema", "estado", "idea", "donde", "numero", "quedo", "volver_si", "fuente")


def leer() -> list[dict]:
    return yaml.safe_load((RAIZ / "config" / "no_funcionaron.yaml").read_text(encoding="utf-8"))


def _llano(t) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if not unicodedata.combining(c))


def buscar(palabras: list[str], xs: list[dict] | None = None) -> list[dict]:
    return [x for x in (leer() if xs is None else xs) if all(_llano(p) in _llano(" ".join(str(x[c]) for c in CAMPOS)) for p in palabras)]


def texto(xs: list[dict]) -> str:
    n = lambda e: sum(1 for x in xs if x["estado"] == e)
    out = ["# Memoria de cosas que no funcionaron", "",
           f"{len(xs)} ideas: {n('no funcionó')} no funcionaron y {n('no se pudo probar')} no se pudieron probar"
           + (f" (a {n('falta el resultado')} les falta el resultado escrito)" if n("falta el resultado") else "") + ".", "",
           "Antes de probar algo nuevo, buscalo acá. «No funcionó» vale para los papeles y los años que se midieron.", ""]
    for tema in dict.fromkeys(x["tema"] for x in xs):
        out += [f"## {tema}", ""]
        for x in sorted((x for x in xs if x["tema"] == tema), key=lambda x: str(x["fecha"]), reverse=True):
            f = str(x["fecha"])
            out += [f"**{x['idea']}** ({f[8:10]}/{f[5:7]}/{f[:4]})", "", f"- Dónde: {x['donde']}", f"- El número: {x['numero']}", f"- Qué quedó: {x['quedo']}",
                    f"- Volver a probar si: {x['volver_si']}", f"- Fuente: {x['fuente']}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1:]:
        for x in buscar(sys.argv[1:]) or [None]:
            print("Nada anotado con eso." if x is None else f"- {x['idea']} ({x['fecha']}, {x['estado']}): {x['numero']} → {x['quedo']}")
    else:
        (RAIZ / "MEMORIA_NO_FUNCIONARON.md").write_text(texto(leer()), encoding="utf-8")
