from datetime import datetime

from mesa.cierre import respaldo_en_hora


def test_manana_solo_a_la_manana():
    assert respaldo_en_hora("manana", datetime(2026, 12, 9, 8, 54))
    assert not respaldo_en_hora("manana", datetime(2026, 12, 8, 19, 26))


def test_diario_no_corre_de_madrugada():
    assert respaldo_en_hora("diario", datetime(2026, 12, 9, 17, 40))
    assert not respaldo_en_hora("diario", datetime(2026, 12, 9, 2, 0))


def test_mensual_sin_franja():
    assert respaldo_en_hora("mensual", datetime(2026, 12, 1, 3, 0))
