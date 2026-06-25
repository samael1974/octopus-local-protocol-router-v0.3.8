"""Verifiche sul secondo livello U.O./uffici da Atto Aziendale."""

from classifier import classify
from organizational_router import suggest_organizational_units


def _unit_names(result):
    return " | ".join(u.get("unita", "") for u in result.get("unita_operative", []))


def test_classify_restituisce_unita_operativa_per_sistemi_informativi():
    result = classify(
        "Malfunzionamento della postazione informatica con interruzione del "
        "servizio di accettazione ambulatoriale. Si richiede coinvolgimento "
        "dei sistemi informativi."
    )

    assert result["ufficio_suggerito"].startswith("I.5 - Sistema informativo")
    assert "UOC Sistemi Informativi" in _unit_names(result)


def test_tirocinio_formativo_propone_uos_formazione():
    units = suggest_organizational_units(
        "Richiesta attivazione convenzione per tirocinio formativo universitario, "
        "modulistica, referenti e percorso autorizzativo interno."
    )

    assert units
    assert units[0]["unita"] == "UOS Formazione"


def test_campagna_informativa_propone_urp_comunicazione():
    units = suggest_organizational_units(
        "Richiesta collaborazione per campagna informativa, uso logo aziendale, "
        "pubblicazione sui canali istituzionali e informazione agli utenti."
    )

    assert units
    assert units[0]["unita"] == "UOS URP Comunicazione e Marketing"


def test_pagamento_fattura_propone_contabilita_bilancio():
    units = suggest_organizational_units(
        "Sollecito pagamento fattura per fornitura di materiale sanitario, "
        "stato della liquidazione e ciclo passivo."
    )

    assert units
    assert units[0]["unita"] == "UOC Contabilità e Bilancio"
