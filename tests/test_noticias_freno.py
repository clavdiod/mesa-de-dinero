"""22/12 (METR): un negocio que se frena es mala noticia, aunque el titular diga "compra de"."""
import pytest
from mesa.agentes.mundo import signo


@pytest.mark.parametrize("t", [
    "Manzano frena la compra de Metrogas por la explosión de Lanús",
    "Manzano frenó la compra de Metrogas tras la trágica explosión en Lanús",
    "Manzano frenó la operación de Metrogas hasta que se definan responsabilidades por la explosión de Lanús",
    "Explosión en Lanús frena la toma de control de Metrogas",
    "YPF suspende la inversión en la planta de GNL",
    "Se cayó la venta de la empresa",
    "Regulators block Nvidia acquisition of Arm",
    "Boeing cancels $2 billion buyback",
])
def test_negocio_frenado_es_malo(t):
    assert signo(t)[0] == -1


@pytest.mark.parametrize("t", [
    "Central Puerto anuncia la compra de un parque solar", "YPF firmó un acuerdo con Eni", "Vista aprobó un dividendo",
    "Pampa invertirá US$ 500 millones", "Apple announces record buyback", "Vista acelera la inversión de US$ 100 millones",
])
def test_lo_bueno_sigue_bueno(t):
    assert signo(t)[0] == 1


@pytest.mark.parametrize("t", ["El Gobierno frena la caída del peso", "El dólar frena la suba", "Metrogas traba amistad", "Frenó la inflación"])
def test_frenar_otra_cosa_no_cuenta(t):
    assert signo(t)[0] == 0


@pytest.mark.parametrize("t", ["ITC Hotels in focus on block deal", "Chevron Win Four Greek Offshore Blocks in Landmark Hydrocarbon Deal",
                               "Chevron Completes Block 49 & 50 Seismic Acquisition in Angola"])
def test_block_deal_no_es_freno(t):
    from mesa.agentes.mundo import FRENO
    assert not FRENO.search(t)
