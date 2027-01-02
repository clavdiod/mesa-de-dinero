"""02/01/2027 (Clau: "que la enseñanza sea hoy así arrancamos el lunes con todo"): adelanta la lección de la semana con los
9 libros nuevos. Solo cambia la parte 📚 del último informe semanal (el resto queda igual) y manda un aviso al celular.
El informe del viernes la reemplaza como siempre. No imprime datos personales. Se puede correr dos veces: no duplica."""
from mesa.agentes.biblioteca import libros
from mesa.nucleo import push
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import ahora

PRINCIPAL = ("las_leyes_del_trading.yaml", "explicar_la_ventaja")
UNA_POR_LIBRO = [
    ("estrategias_avanzadas_de_futuros.yaml", "una_regla_muchos_mercados"),
    ("las_leyes_del_trading.yaml", "saber_por_que_operas"),
    ("probar_sistemas_de_trading.yaml", "acertar_mucho_no_es_ganar"),
    ("analisis_tecnico_con_evidencia.yaml", "miles_de_reglas_ninguna_paso"),
    ("carteras_inteligentes.yaml", "uno_por_ciento_de_costo"),
    ("trading_sistematico.yaml", "limite_de_velocidad"),
    ("el_hombre_que_descifro_el_mercado.yaml", "sobrevivir_primero"),
    ("trading_cuantitativo.yaml", "no_meter_mano"),
    ("rendimientos_esperados.yaml", "billetes_de_loteria"),
]
TITULO = "📚 La lección para arrancar el lunes"
NUEVOS = "📚 Una enseñanza de cada libro nuevo"


def secciones() -> list[dict]:
    lbs = {lb["archivo"]: lb for lb in libros()}
    idea = lambda arch, clave: next(i for i in lbs[arch]["ideas"] if i["clave"] == clave)
    p = idea(*PRINCIPAL)
    return [
        {"titulo": f"📚 La lección de la semana · {lbs[PRINCIPAL[0]]['titulo']}", "lineas": [
            f"La idea: {p['idea']}", f"En criollo: {p['en_criollo']}", f"Cómo la usa la mesa: {p['en_la_mesa']}"]},
        {"titulo": NUEVOS, "lineas": [f"• {lbs[a]['titulo'].split(' (')[0]}: {idea(a, c)['en_criollo']}" for a, c in UNA_POR_LIBRO]}]


def publicar(a) -> bool:
    inf = a.get("informe/semanal")
    if not inf or not inf.get("secciones"):
        return False
    resto = [s for s in inf["secciones"] if "lección de la semana" not in s["titulo"].lower() and s["titulo"] != NUEVOS]
    a.put("informe/semanal", {**inf, "secciones": secciones() + resto})
    t = ahora()
    texto = ("Antes de comprar, explicá en cinco minutos por qué vas a ganar. Si te trabás, no compres. En el informe de la "
             "semana tenés una enseñanza de cada uno de los 9 libros nuevos.")
    al = [x for x in a.get("ui/alertas") or [] if not (x.get("ticker") == TITULO and x.get("fecha") == t.date().isoformat())]
    a.put("ui/alertas", ([{"fecha": t.date().isoformat(), "hora": t.strftime("%H:%M"), "ticker": TITULO, "tipo": "informe", "texto": texto}] + al)[:60])
    r = push.avisar(a, TITULO, texto)
    guardado = (a.get("informe/semanal") or {}).get("secciones") or []
    print(f"::notice::lección guardada: {guardado[:2] == secciones()}; informe del {inf.get('fecha')}; avisos enviados: {r.get('enviadas', 0)}")
    return True


if __name__ == "__main__":
    if not publicar(almacen_por_defecto()):
        raise SystemExit("No hay informe semanal guardado: no se cambió nada.")
