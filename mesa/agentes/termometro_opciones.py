"""Termómetro de Opciones (17/12, MODO SOMBRA). Pedido de Clau a partir de un manual de opciones de Bitget:
la Mesa de Opciones (agente 37) ya le pregunta a la mesa principal por la dirección del papel, pero nada de lo que
ve el mercado de opciones volvía al resto de la mesa. Esto lo devuelve, con tres lecturas:

- Termómetro: volatilidad implícita (IV) de las opciones líquidas cerca del precio, 15 a 60 días. Es cuánto
  movimiento espera el mercado. Se compara contra sus propios valores guardados (percentil): no hay historia de IV
  descargable en BYMA, así que se guarda un valor por día y por papel.
- Miedo: volumen de puts sobre volumen de calls del día, y el sesgo (IV de puts fuera del dinero menos IV de calls
  fuera del dinero). Puts mucho más pedidos y más caros que lo normal = el mercado paga por cubrirse.
- IV para el Analista de Colas: se le pasa la IV del día para que simule también con la volatilidad que espera
  el mercado, no solo con la del pasado (ver colas.analizar(iv=...)).

17/12 (Clau: "que los analistas usen todos estos análisis"): deja de ser sombra.
- Colas usa la IV en cada ficha en frío: la chance de tocar el stop es la mayor entre histórico e IV.
- Riesgo: Termómetro ALTO en GGAL (el mercado) o en el papel → medio tamaño, como con clima malo.
  Miedo en opciones → aviso (no frena: la mesa decide en frío, no por pánico).
- El Jefe recibe la lectura del termómetro en su contexto.
Cero consultas nuevas a IOL: usa la cadena y el panel que _mesa_opciones() ya bajó. Cero tokens.
"""
from __future__ import annotations

from datetime import date

from . import opciones as OP

DIAS_MIN, DIAS_MAX = 15, 60   # vencimientos que se miran
BANDA_ATM = 0.06              # "cerca del precio": strike a ±6% del spot
HIST_MIN = 20                 # ruedas guardadas para empezar a hablar de alto/bajo
HIST_UTIL = 60                # ruedas para que el percentil sea confiable (~3 meses)
HIST_MAX = 260                # ~1 año por papel
ALTO, BAJO = 80, 20           # percentiles
MERCADO = "GGAL"              # el papel con opciones líquidas: termómetro del mercado local

HOY: dict = {}                # termómetro vigente en la ronda (lo carga ronda.py); vacío = sin datos


def cargar(term: dict | None, hoy: date) -> None:
    """Deja disponible el termómetro del día para Riesgo, Colas y el Jefe. Uno de otro día no cuenta."""
    HOY.clear()
    if term and term.get("fecha") == hoy.isoformat():
        HOY.update(term)


def de(tk: str | None) -> dict | None:
    tk = str(tk or "").upper()
    for p in HOY.get("papeles") or []:
        if p.get("ticker") == tk or (tk[:-1] == p.get("ticker") and tk.endswith(("D", "C"))):
            return p
    return None


def iv_de(tk: str | None) -> float | None:
    return (de(tk) or {}).get("iv")


def para_riesgo(tk: str | None) -> dict:
    """Lo que Riesgo usa: medio tamaño si el mercado o el papel están con IV ALTA; aviso si hay miedo."""
    out = {"reducir": False, "avisos": []}
    m, p = de(MERCADO), de(tk)
    for x, quien in ((m, "el mercado (opciones de GGAL)"), (p if p is not m else None, "este papel")):
        if x and x.get("nivel") == "alto":
            out["reducir"] = True
            out["avisos"].append(f"Opciones: {quien} con volatilidad implícita ALTA (percentil {x['percentil_iv']}): se esperan movimientos grandes")
    if m and m.get("miedo"):
        out["avisos"].append("Opciones: miedo en GGAL (muchos más puts que lo normal y más caros). Solo aviso: no frena")
    return out


def texto_corto() -> str:
    """Una línea para el contexto del Jefe."""
    m = de(MERCADO)
    if not m or not m.get("iv"):
        return ""
    t = f"Opciones GGAL: IV {m['iv'] * 100:.0f}%"
    t += f" ({m['nivel']}, percentil {m['percentil_iv']})" if m.get("nivel") else " (sin historia suficiente)"
    if m.get("miedo"):
        t += ", MIEDO (puts muy pedidos y caros)"
    return t


def _mediana(xs: list[float]) -> float | None:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _liquidas(cad: list[dict]) -> list[dict]:
    return [o for o in cad if OP.experto_liquidez(o)[0] and DIAS_MIN <= o.get("dias", 0) <= DIAS_MAX and o.get("iv")]


def iv_cerca(cad: list[dict], spot: float) -> float | None:
    """IV mediana de las opciones líquidas cerca del precio (calls y puts)."""
    xs = [o["iv"] for o in _liquidas(cad) if abs(o["strike"] / spot - 1) <= BANDA_ATM]
    m = _mediana(xs)
    return round(m, 3) if m else None


def sesgo(cad: list[dict]) -> float | None:
    """IV de puts fuera del dinero (delta -0,35 a -0,15) menos IV de calls fuera del dinero (0,15 a 0,35), en puntos."""
    liq = [o for o in _liquidas(cad) if o.get("delta") is not None]
    ivp = _mediana([o["iv"] for o in liq if o["tipo"] == "P" and -0.35 <= o["delta"] <= -0.15])
    ivc = _mediana([o["iv"] for o in liq if o["tipo"] == "C" and 0.15 <= o["delta"] <= 0.35])
    return round((ivp - ivc) * 100, 1) if ivp and ivc else None


def put_call(cad: list[dict]) -> dict:
    """Volumen del día (contratos) de puts y de calls, todas las series del papel."""
    vp = sum(o.get("volumen") or 0 for o in cad if o.get("tipo") == "P")
    vc = sum(o.get("volumen") or 0 for o in cad if o.get("tipo") == "C")
    return {"vol_puts": vp, "vol_calls": vc, "ratio": round(vp / vc, 2) if vc else None}


def percentil(valor: float | None, historia: list[float]) -> float | None:
    """Qué parte de los valores guardados es menor o igual que el de hoy (0-100)."""
    h = [x for x in historia if x is not None]
    if valor is None or len(h) < HIST_MIN:
        return None
    return round(sum(1 for x in h if x <= valor) / len(h) * 100)


def _de(historia: list[dict], tk: str, campo: str, hoy: date) -> list[float]:
    return [d.get(campo) for d in historia if d.get("ticker") == tk and d.get("fecha") != hoy.isoformat()]


def leer(tk: str, spot: float, cad: list[dict], historia: list[dict], hoy: date) -> dict:
    """Las lecturas de un papel, contra sus propios días guardados (sin contar hoy)."""
    iv = iv_cerca(cad, spot)
    sg = sesgo(cad)
    pc = put_call(cad)
    h_iv = _de(historia, tk, "iv", hoy)
    n = len([x for x in h_iv if x is not None])
    p_iv = percentil(iv, h_iv)
    med_pc = _mediana(_de(historia, tk, "put_call", hoy))
    med_sg = _mediana(_de(historia, tk, "sesgo", hoy))

    if iv is None:
        termo = "sin opciones líquidas cerca del precio: no hay lectura"
    elif p_iv is None:
        termo = f"el mercado espera {iv * 100:.0f}% anual; juntando historia ({n} de {HIST_UTIL} ruedas) para saber si es alto"
    elif p_iv >= ALTO:
        termo = f"ALTO: {iv * 100:.0f}% anual, más que el {p_iv}% de los días guardados; el mercado espera movimientos grandes"
    elif p_iv <= BAJO:
        termo = f"BAJO: {iv * 100:.0f}% anual, menos que el {100 - p_iv}% de los días guardados; el mercado está tranquilo"
    else:
        termo = f"normal: {iv * 100:.0f}% anual (percentil {p_iv})"

    miedo_pc = bool(pc["ratio"] and med_pc and pc["ratio"] >= 1.5 * med_pc)
    miedo_sg = bool(sg is not None and med_sg is not None and sg >= med_sg + 5)
    if med_pc is None and med_sg is None:
        miedo = "juntando historia para comparar"
    elif miedo_pc and miedo_sg:
        miedo = "MIEDO: se compran muchos más puts que lo normal y además están más caros; el mercado paga por cubrirse"
    elif miedo_pc or miedo_sg:
        miedo = ("se compran más puts que lo normal" if miedo_pc else "los puts están más caros que lo normal") + ", sin la otra señal"
    else:
        miedo = "sin señales de miedo"

    return {"ticker": tk, "spot": spot, "iv": iv, "percentil_iv": p_iv, "dias_guardados": n,
            "sesgo": sg, "sesgo_normal": round(med_sg, 1) if med_sg is not None else None,
            "put_call": pc["ratio"], "put_call_normal": round(med_pc, 2) if med_pc else None,
            "vol_puts": pc["vol_puts"], "vol_calls": pc["vol_calls"],
            "nivel": ("alto" if p_iv is not None and p_iv >= ALTO else "bajo" if p_iv is not None and p_iv <= BAJO
                      else "normal" if p_iv is not None else None),
            "miedo": miedo_pc and miedo_sg, "termometro": termo, "lectura_miedo": miedo}


def termometro(cads: dict[str, tuple[float, list[dict]]], historia: list[dict], hoy: date) -> dict:
    """cads: ticker -> (spot, cadena de OP.cadena). Devuelve las lecturas y las IV para el Analista de Colas."""
    papeles = [leer(tk, spot, cad, historia, hoy) for tk, (spot, cad) in cads.items()]
    papeles.sort(key=lambda p: (p["iv"] is None, p["ticker"] != "GGAL", p["ticker"]))
    return {"fecha": hoy.isoformat(), "modo": "sombra", "papeles": papeles,
            "ivs": {p["ticker"]: p["iv"] for p in papeles if p["iv"]}}


def registrar(historia: list[dict], term: dict) -> list[dict]:
    """Un valor por día y por papel: el último de la rueda pisa a los anteriores (el volumen del día es acumulado)."""
    f = term.get("fecha")
    nuevos = {p["ticker"]: {"fecha": f, "ticker": p["ticker"], "iv": p["iv"], "sesgo": p["sesgo"], "put_call": p["put_call"]}
              for p in term.get("papeles") or [] if p.get("iv") or p.get("put_call")}
    out = [d for d in historia or [] if not (d.get("fecha") == f and d.get("ticker") in nuevos)] + list(nuevos.values())
    por_tk: dict[str, list[dict]] = {}
    for d in sorted(out, key=lambda d: d.get("fecha") or ""):
        por_tk.setdefault(d.get("ticker"), []).append(d)
    return [d for xs in por_tk.values() for d in xs[-HIST_MAX:]]
