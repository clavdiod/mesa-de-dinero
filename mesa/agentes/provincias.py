"""31/12/2026 (Clau, por un tweet de @juanjovazquez57): seguir los bonos en dólares de provincias y avisar cuando uno sirve para cobrar renta.

"Para cobrar" no los miraba: el tope de 6 años dejaba afuera a Santa Fe 2034 (SFD34) y a los demás largos. Los pagos salen de BYMA y los
precios de data912, todo gratis: no gasta consultas de IOL.

Dos controles separados antes de avisar:
- SUPERVISOR: ¿conviene? Poca diferencia entre puntas, mínimo de compra confirmado, paga al menos 1 punto más que las ONs de plazo parecido
  (pero no tanto que sea señal de problema), noticias leídas y sin nada grave, y riesgo país que no esté alto ni subiendo fuerte.
- AUDITOR: ¿los datos son buenos? Rehace la cuenta contra la TIR que publica BYMA, revisa que el cronograma esté completo, que el precio sea de
  hoy, que no haya una baja de calificación y que no lo tengas ya.
Avisa una vez cada 30 días por bono, de a uno: el que más rinde de los que pasan. Si ya tenés uno y aparece un problema serio, avisa para revisarlo.

LÍMITE: estos umbrales son prudentes, NO están probados con la historia (casi todos estos bonos nacieron en 2025 y 2026). Es para cobrar renta un año
o más, no para ganar rápido. No pasa por el Comité, no vota y no compra: la orden la pone Clau.
"""
from __future__ import annotations

from datetime import date, timedelta

MAX_ANIOS = 9.0
SPREAD_AVISO = 1.0
PREMIO_MIN, PREMIO_MAX = 1.0, 4.0   # puntos de TIR sobre la mediana de las ONs de plazo parecido
RP_TOPE, RP_SUBA = 1000, 10.0       # riesgo país máximo, y suba % en 20 ruedas que frena
RP_VIEJO = 6                        # días
DIF_TIR = 1.0                       # nuestra TIR contra la de BYMA
DIAS_REPETIR = 30
SENSIBILIDAD = 0.40                 # puntos de TIR por punto de riesgo país: la más alta que mide Cohen para provincias (Córdoba y San Juan)
SUSTO = 400                         # puntos de riesgo país del escenario malo
COMISION = 1.2


def _n(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _f(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def riesgo_pais(serie: dict | None, hoy: date) -> dict:
    """{valor, suba_20 (%), motivo}. Sin dato fresco, motivo dice por qué."""
    ps = sorted((str(k)[:10], float(v)) for k, v in (serie or {}).items() if v)
    ps = [p for p in ps if p[0] <= hoy.isoformat()]
    if len(ps) < 21 or (hoy - date.fromisoformat(ps[-1][0])).days > RP_VIEJO:
        return {"valor": None, "suba_20": None, "motivo": "no hay riesgo país reciente para comparar"}
    v, s = ps[-1][1], (ps[-1][1] / ps[-21][1] - 1) * 100
    m = (f"el riesgo país está en {_n(v, 0)}, arriba de {_n(RP_TOPE, 0)}" if v > RP_TOPE else
         f"el riesgo país subió {_n(s, 0)}% en 20 ruedas" if s > RP_SUBA else None)
    return {"valor": v, "suba_20": round(s, 1), "motivo": m}


def premio(x: dict, ons: list[dict]) -> float | None:
    """Puntos de TIR que paga de más contra las ONs en dólares de plazo parecido (mediana, 3 o más)."""
    from statistics import median
    ts = [y["tir"] for y in ons if y.get("duration") is not None and x.get("duration") is not None and abs(y["duration"] - x["duration"]) <= 1.5]
    return round(x["tir"] - median(ts), 2) if len(ts) >= 3 else None


def supervisor(x: dict, rp: dict) -> list[str]:
    """Motivos para NO avisar. Vacío = ok."""
    n, p = x.get("noticias") or {}, x.get("premio")
    return [m for m, c in (
        (f"diferencia entre puntas de {_n(x['spread_pct'])}%", x["spread_pct"] > SPREAD_AVISO),
        ("mínimo de compra sin confirmar", not x.get("lamina_minima")),
        ("no hay ONs parecidas para comparar", p is None),
        (f"paga {_n(-p)} puntos menos que las ONs parecidas" if (p or 0) < 0 else f"paga solo {_n(p or 0)} puntos más que las ONs parecidas", p is not None and p < PREMIO_MIN),
        (f"paga {_n(p or 0)} puntos más que las ONs parecidas: demasiado, el mercado duda", p is not None and p > PREMIO_MAX),
        ("no se pudieron leer las noticias", not (n.get("revisado") and n.get("n"))),
        ("noticias serias sobre su capacidad de pago", bool(n.get("serias"))),
        (rp.get("motivo") or "", bool(rp.get("motivo")))) if c]


def auditor(x: dict, hoy: date, fecha_panel: str | None, malas: set[str]) -> list[str]:
    """Motivos para frenar por los datos. Vacío = ok."""
    cr, tb = x.get("cronograma") or [], x.get("tir_byma")
    # al vencer tiene que quedar todo devuelto: el último pago con capital es el último del cronograma
    completo = bool(cr) and cr[-1]["amortizacion"] > 0 and abs(sum(f["amortizacion"] for f in cr) - (x.get("residual") or 0)) < 0.5 \
        and cr[0]["fecha"] <= (hoy + timedelta(days=200)).isoformat()
    return [m for m, c in (
        ("el precio no es de hoy", fecha_panel != hoy.isoformat()),
        ("BYMA no publica su TIR para comparar", tb is None),
        (f"nuestra TIR ({_n(x['tir'])}%) no coincide con la de BYMA ({_n(tb or 0)}%)", tb is not None and abs(x["tir"] - tb) > DIF_TIR),
        ("cronograma de pagos incompleto", not completo),
        ("calificación en baja", bool({x["ticker"], x.get("base")} & malas)),
        ("ya lo tenés", bool(x.get("ya_tenes")))) if c]


def escenario(x: dict) -> float:
    """Resultado a un año (%), con renta y comisión, si el riesgo país sube SUSTO puntos y se queda ahí. Aproximado."""
    r = x["tir"] / 100
    baja = x["duration"] / (1 + r) * SENSIBILIDAD * SUSTO / 100
    return round((x.get("renta_actual_pct") or 0) - baja - COMISION, 1)


def evaluar(prop: dict, hoy: date, fecha_panel: str | None, serie_rp: dict | None, malas: set[str] | None = None) -> None:
    """Le agrega a cada bono de prop['provincias'] el visto (o el motivo del freno) de los dos controles. No saca a ninguno de la lista."""
    rp = riesgo_pais(serie_rp, hoy)
    for x in prop.get("provincias") or []:
        x["premio"] = premio(x, prop.get("ons_aptas") or [])
        s, a = supervisor(x, rp), auditor(x, hoy, fecha_panel, malas or set())
        x["control"] = {"supervisor": s, "auditor": a, "ok": not s and not a, "si_sube_riesgo": escenario(x)}


def aviso_compra(prop: dict, hoy: date, avisados: dict) -> dict | None:
    """El que más rinde de los que pasan los dos controles y no se avisó en 30 días. None si no hay."""
    lim = (hoy - timedelta(days=DIAS_REPETIR)).isoformat()
    ok = [x for x in prop.get("provincias") or [] if (x.get("control") or {}).get("ok") and str(avisados.get(x["base"]) or "") <= lim]
    if not ok:
        return None
    x = max(ok, key=lambda y: y["tir"])
    e, p = x["ejemplo"], x["proximo"]
    peor = x["control"]["si_sube_riesgo"]
    txt = (f"Para cobrar renta en dólares: bono de {x['emisor'].title()} ({x['base']}, en dólares {x['ticker']}). Comprá con orden límite hasta US$ {_n(x['precio'], 2)} "
           f"cada 100. Con US$ {_n(e['costo'], 0)} comprás {_n(e['nominales'], 0)} nominales y cobrás US$ {_n(e['cobras_12m'], 0)} en 12 meses; el primer pago es el {_f(p['fecha'])}. "
           f"Si lo tenés hasta el final ({_f(x['vence'])}) rinde {_n(x['tir'])}% por año. Pensalo para tenerlo un año o más. "
           f"Riesgo: si el riesgo país sube {SUSTO} puntos, en un año quedarías cerca de {'+' if peor > 0 else ''}{_n(peor)}%; en una crisis, peor. "
           "✅ Supervisor y auditor de acuerdo. La regla es prudente, pero no está probada con la historia: usá una parte chica.")
    return {"base": x["base"], "titulo": f"💵 {x['base']} (para cobrar)", "texto": txt}


def avisos_revisar(mias: list[dict], hoy: date, malas: set[str], avisados: dict) -> list[dict]:
    """Los que ya tenés y tienen un problema serio: mirar si conviene salir. No dice "vendé" sola."""
    lim, out = (hoy - timedelta(days=DIAS_REPETIR)).isoformat(), []
    for x in mias or []:
        ms = [m for m, c in (("le bajaron la calificación", bool({x["ticker"], x["base"]} & malas)),
                             ("hay varias noticias serias sobre su capacidad de pago", bool((x.get("noticias") or {}).get("grave")))) if c]
        if ms and str(avisados.get("rev:" + x["base"]) or "") <= lim:
            out.append({"base": "rev:" + x["base"], "titulo": f"🔎 {x['base']} (revisar)",
                        "texto": f"Tu bono de {x['emisor'].title()} ({x['base']}): {' y '.join(ms)}. Miralo antes de la próxima rueda y decidí si seguís."})
    return out


def correr(almacen, prop: dict, hoy: date, hora: str, fecha_panel: str | None, malas: set[str], avisar=None) -> int:
    """Evalúa, guarda y manda los avisos. Devuelve cuántos (el registro es público: no se imprime qué bono tenés)."""
    serie = ((almacen.get("macro/series") or {}).get("series") or {}).get("riesgo_pais")
    evaluar(prop, hoy, fecha_panel, serie, malas)
    ya = almacen.get("renta_fija/provincias_avisos") or {}
    c = aviso_compra(prop, hoy, ya)
    avs = ([c] if c else []) + avisos_revisar(prop.get("provincias_mias") or [], hoy, malas, ya)
    if not avs:
        return 0
    if avisar is None:
        from ..nucleo.push import avisar
    almacen.put("renta_fija/provincias_avisos", {**ya, **{v["base"]: hoy.isoformat() for v in avs}})
    al = almacen.get("ui/alertas") or []
    almacen.put("ui/alertas", ([{"fecha": hoy.isoformat(), "hora": hora, "ticker": v["titulo"], "tipo": "para_cobrar", "texto": v["texto"]} for v in avs] + al)[:60])
    for v in avs:
        avisar(almacen, v["titulo"], v["texto"], True)
    return len(avs)
