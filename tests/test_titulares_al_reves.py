"""29/12/2026 (Clau): lo malo que se niega o se termina no es una mala noticia (queda neutra, nunca buena). Lo dudoso sigue siendo malo."""
import pytest
from mesa.agentes.mundo import signo


@pytest.mark.parametrize("t", [
    "Adobe Opens New Office Tower and Pledges No Companywide Layoffs in 2023",
    "Adobe pledges no companywide layoffs in 2023, bucking the tech industry trend",
    "Spotify Customers Drop Class Action Lawsuit Over ‘Car Thing’ Device Deactivation",
    "‘Car Thing’ Class Action Lawsuit Voluntarily Dismissed After Spotify Begins Issuing Refund",
    "Pfizer Gets 401(k) Plan Fee Lawsuit Tossed", "Judge dismisses shareholder lawsuit against Tesla", "Microsoft denies more layoffs",
    "Ternium descarta despidos en San Nicolás", "YPF: no habrá despidos en la refinería", "Molinos desmiente el cierre de la planta",
    "Levantan el paro en Aluar", "La Justicia rechazó la demanda contra YPF", "Metrogas: fuerte demanda de gas por la ola de frío",
])
def test_lo_malo_que_se_niega_queda_neutro(t):
    assert signo(t)[0] == 0


@pytest.mark.parametrize("t", [
    "Ternium no descarta despidos", "La empresa negocia para evitar la quiebra", "YPF apela: rechazaron la demanda en primera instancia",
    "Disney seeks to dismiss wrongful death lawsuit over widower’s Disney+ free trial", "Pfizer, Moderna lose bids to escape Bayer US mRNA patent lawsuit",
    "Qualcomm’s Snapdragon chips in trouble after judge refuses to dismiss lawsuit", "Court revives dismissed lawsuit against Uber",
    "Judge tosses part of lawsuit against Meta", "Tesla stock drops after lawsuit", "Boeing faces lawsuit, no layoffs planned",
    "No end to layoffs at Intel", "Intel announces layoffs", "Ternium paralizó el alto horno y hay 220 despidos", "Nueva demanda contra Edenor",
    "Judge denies Google motion to dismiss lawsuit", "Apple wants lawsuit dismissed", "Marcha masiva en San Nicolás por los despidos en Ternium",
    "Aluar sin acuerdo: sigue el paro",
])
def test_lo_que_sigue_siendo_malo(t):
    assert signo(t)[0] == -1


@pytest.mark.parametrize("t", ["Adobe raises guidance", "YPF anuncia recompra de acciones"])
def test_lo_bueno_no_cambia(t):
    assert signo(t)[0] == 1
