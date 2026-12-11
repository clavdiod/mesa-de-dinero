"""Seguimiento de las compras grandes revisadas (03/12, pedido de Clau con CADO: "cuando veamos movimientos como este está
bueno seguirlos para aprender entre todos los agentes").

Cada vez que la mesa revisa una compra grande y dice ENTRAR o NO ENTRAR, la anota con el precio al que la hubieras
comprado (la punta vendedora de ese momento) y la sigue sola, sin comprar nada:
- al cierre de cada día guarda el precio;
- a la semana (5 ruedas) y al mes (20 ruedas) dice cómo le fue y si la mesa acertó;
- un NO ENTRAR acierta si, comprando ahí y vendiendo a la semana o al mes, no se ganaba nada después de la comisión
  (1,2% ida y vuelta); un ENTRAR acierta si sí se ganaba.

Lo que se aprende vuelve a la mesa: el próximo aviso de compra grande dice cuántas veces acertó la mesa antes, el
informe del viernes muestra el balance, y si con 10 casos o más los NO ENTRAR fallan más de lo que aciertan, el
informe avisa que la regla está frenando oportunidades buenas para revisarla con Clau (no se cambia sola).
No es cartera ni posición en papel: no cuenta para el capital ni para el ranking de analistas.
"""
from __future__ import annotations

from datetime import date

COMISION = 1.2          # % ida y vuelta (config/mesa.yaml: comision_ida_vuelta_pct)
PLAZOS = {5: "a la semana", 20: "al mes"}
MAX_CASOS = 500
MIN_CASOS = 10          # casos al mes para sacar conclusiones

# El caso que originó esto: CADO, ronda 03/12 15:00, la mesa dijo no entrar y la punta vendedora estaba en $529.
SEMILLA = [{"id": "CADO-2026-12-03", "ticker": "CADO", "fecha": "2026-12-03", "hora": "15:00", "entrar": False,
            "precio_ref": 529.0, "motivos": ["entre la punta compradora y la vendedora hay 2,5%",
                                              "la revisión en frío no acompaña (pegada a un piso, 514)"],
            "cierres": {}, "resultados": {}}]


def _n(x, d=0):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _dm(f: str) -> str:
    return f"{f[8:10]}/{f[5:7]}"


def cargar(almacen) -> list[dict]:
    lista = almacen.get("papel/compras_grandes")
    if lista is None:
        lista = [dict(x, cierres={}, resultados={}) for x in SEMILLA]
    return lista if isinstance(lista, list) else []


def anotar(lista: list[dict], revisadas: list[dict], hoy: date, hora: str | None) -> bool:
    """Anota cada compra grande revisada hoy (una por papel y por día; si cambia el veredicto en el día, vale el primero)."""
    h = hoy.isoformat()
    ya = {x.get("id") for x in lista}
    nuevo = False
    for r in revisadas:
        tk = str(r.get("ticker") or "").replace("⭐", "").strip().split(":")[0].split(" ")[0].upper()
        pr = r.get("precio_ref")
        if not tk or not pr or f"{tk}-{h}" in ya:
            continue
        lista.append({"id": f"{tk}-{h}", "ticker": tk, "fecha": h, "hora": hora, "entrar": bool(r.get("entrar")),
                      "precio_ref": round(float(pr), 2), "motivos": list(r.get("motivos") or [])[:4],
                      "cierres": {}, "resultados": {}})
        ya.add(f"{tk}-{h}")
        nuevo = True
    if len(lista) > MAX_CASOS:
        del lista[: len(lista) - MAX_CASOS]
    return nuevo


def _acerto(entrar: bool, neto: float) -> bool:
    return neto > 0 if entrar else neto <= 0


def actualizar(lista: list[dict], precios: dict[str, dict], hoy: date) -> list[str]:
    """Al cierre: guarda el precio de hoy de cada caso abierto. Devuelve las novedades (casos que cumplen semana o mes)."""
    h = hoy.isoformat()
    novedades = []
    for x in lista:
        if x.get("fecha", "") >= h or "20" in (x.get("resultados") or {}):
            continue
        t = precios.get(x["ticker"]) or {}
        ult = t.get("ultimo")
        if not ult:
            continue
        cie = x.setdefault("cierres", {})
        if h in cie:
            continue
        cie[h] = float(ult)
        ruedas = len(cie)
        if ruedas in PLAZOS:
            dif = (cie[h] / x["precio_ref"] - 1) * 100
            neto = dif - COMISION
            ok = _acerto(x.get("entrar"), neto)
            x.setdefault("resultados", {})[str(ruedas)] = {"fecha": h, "precio": cie[h], "dif_pct": round(dif, 2),
                                                           "neto_pct": round(neto, 2), "acerto": ok}
            dijo = "ENTRAR" if x.get("entrar") else "no entrar"
            novedades.append(f"{'✅' if ok else '❌'} {x['ticker']} {PLAZOS[ruedas]}: la mesa dijo {dijo} el {_dm(x['fecha'])} a ${_n(x['precio_ref'], 2)}; "
                             f"hoy ${_n(cie[h], 2)} ({'+' if dif >= 0 else ''}{_n(dif, 1)}%, {'+' if neto >= 0 else ''}{_n(neto, 1)}% después de comisión): "
                             f"{'acertó' if ok else 'se equivocó'}.")
    return novedades


def balance(lista: list[dict], plazo: str = "20") -> dict:
    """Cuántas veces acertó la mesa con cada veredicto, a la semana ('5') o al mes ('20')."""
    out = {}
    for clave, entrar in (("no_entrar", False), ("entrar", True)):
        rs = [x["resultados"][plazo] for x in lista if bool(x.get("entrar")) == entrar and plazo in (x.get("resultados") or {})]
        if rs:
            out[clave] = {"casos": len(rs), "aciertos": sum(r["acerto"] for r in rs),
                          "acierto_pct": round(sum(r["acerto"] for r in rs) / len(rs) * 100),
                          "neto_pct": round(sum(r["neto_pct"] for r in rs) / len(rs), 2)}
    out["en_curso"] = sum(1 for x in lista if plazo not in (x.get("resultados") or {}))
    return out


def frase_aviso(lista: list[dict], entrar: bool) -> str:
    """Para el aviso de una compra grande nueva: cómo le fue antes a la mesa con el mismo veredicto."""
    for plazo, cuando in (("20", "al mes"), ("5", "a la semana")):
        b = balance(lista, plazo).get("entrar" if entrar else "no_entrar")
        if b and b["casos"] >= 3:
            return (f" Seguimiento propio: de {b['casos']} compras grandes en que la mesa dijo {'ENTRAR' if entrar else 'no entrar'}, "
                    f"acertó {b['aciertos']} {cuando} ({'+' if b['neto_pct'] >= 0 else ''}{_n(b['neto_pct'], 1)}% neto promedio si se compraba).")
    return ""


def lineas_informe(lista: list[dict]) -> list[str]:
    """Para el informe del viernes (sección de aprendizaje)."""
    if not lista:
        return []
    lin = []
    b20, b5 = balance(lista, "20"), balance(lista, "5")
    partes = []
    for clave, nom in (("no_entrar", "NO ENTRAR"), ("entrar", "ENTRAR")):
        for b, cuando in ((b5.get(clave), "a la semana"), (b20.get(clave), "al mes")):
            if b:
                partes.append(f"{nom} {cuando}: acertó {b['aciertos']} de {b['casos']} ({'+' if b['neto_pct'] >= 0 else ''}{_n(b['neto_pct'], 1)}% neto si se compraba)")
    abiertos = [x for x in lista if "20" not in (x.get("resultados") or {})]
    txt = "🔍 Compras grandes que la mesa revisó y sigue sola: "
    txt += ("; ".join(partes) + ". " if partes else "todavía sin casos cumplidos. ")
    if abiertos:
        txt += f"En seguimiento: {', '.join(sorted({x['ticker'] for x in abiertos})[:8])}."
    lin.append(txt)
    ne = b20.get("no_entrar")
    if ne and ne["casos"] >= MIN_CASOS and ne["acierto_pct"] < 50:
        lin.append(f"⚠️ Los NO ENTRAR de compras grandes fallan más de lo que aciertan al mes ({ne['acierto_pct']}% en {ne['casos']} casos): "
                   "la regla está frenando oportunidades buenas. Conviene revisarla (spread, revisión en frío) antes de seguir usándola igual.")
    en = b20.get("entrar")
    if en and en["casos"] >= MIN_CASOS and en["acierto_pct"] < 50:
        lin.append(f"⚠️ Los ENTRAR de compras grandes aciertan menos de la mitad al mes ({en['acierto_pct']}% en {en['casos']} casos): conviene endurecer la revisión.")
    return lin
