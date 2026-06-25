from classifier import classify


def test_ascensore_ospedale_va_a_servizi_tecnici_non_risk_o_it():
    text = (
        "Oggetto: Segnalazione malfunzionamento ascensori\n\n"
        "Si segnala il malfunzionamento di uno degli ascensori presso "
        "l'Ospedale di Villafranca di Verona. L'ascensore risulta fuori "
        "servizio e presenta anomalie di funzionamento, causando disagi a "
        "pazienti, visitatori e personale. Considerata l'importanza "
        "dell'impianto per persone con ridotta mobilita', si richiede una "
        "verifica tecnica e il ripristino della piena funzionalita' nel piu' "
        "breve tempo possibile."
    )

    result = classify(text)
    units = result.get("unita_operative", [])
    primary = units[0]["unita"] if units else ""

    assert result["ufficio_suggerito"].startswith("VII.2 -")
    assert result["priorita"] == "Media"
    assert primary == "UOC Servizi Tecnici e Patrimoniali"
    assert primary != "UOS Risk Management"
    assert primary != "UOC Sistemi Informativi"
