"""21/12/2026: Clau no veía mensajes en días quietos (todos los partes "sin cambios" llegan en silencio)."""
from mesa.ronda import con_sonido_cada_hora

SIN = {"importante": False, "titulo": "Sin cambios", "cuerpo": "…", "silencioso": True, "tag": "mesa-ronda"}


def test_silencioso_suena_si_paso_una_hora():
    av = con_sonido_cada_hora(SIN, 1000.0, 1000.0 + 3600)
    assert av["silencioso"] is False and av["tag"] == "mesa" and av["titulo"].startswith("✅ La mesa sigue andando")


def test_silencioso_sigue_callado_dentro_de_la_hora():
    assert con_sonido_cada_hora(SIN, 1000.0, 1000.0 + 600) == SIN


def test_sin_registro_previo_suena():
    assert con_sonido_cada_hora(SIN, None, 5000.0)["silencioso"] is False


def test_aviso_que_ya_suena_no_cambia():
    av = {"importante": True, "titulo": "🗳️ Comité: comprar X", "cuerpo": "…"}
    assert con_sonido_cada_hora(av, None, 5000.0) is av
