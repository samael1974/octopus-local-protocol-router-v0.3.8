"""Stress test su interruzione accettazione ambulatoriale."""

from classifier import classify
from utils import scan_pii


TEXT = """Oggetto: Segnalazione urgente su interruzione temporanea del servizio di accettazione ambulatoriale

Corpo:
Buongiorno, si segnala che nella mattinata odierna il servizio di accettazione ambulatoriale ha subito ripetute interruzioni a causa di un malfunzionamento della postazione informatica utilizzata per registrare gli accessi degli utenti. La situazione ha generato rallentamenti nelle attività programmate, accumulo di persone in sala d'attesa e difficoltà per gli operatori nel verificare appuntamenti e prestazioni già prenotate. Non risultano, allo stato, eventi clinici avversi né dati personali allegati alla presente comunicazione. Si chiede di individuare l'ufficio competente per la verifica tecnica del problema, valutare l'eventuale coinvolgimento dei sistemi informativi e indicare se sia necessario attivare misure organizzative temporanee per garantire la continuità del servizio e una corretta informazione agli utenti.
"""


def _all_names(result):
    names = [result.get("ufficio_suggerito") or ""]
    names.extend(c.get("ufficio", "") for c in result.get("co_routing", []))
    names.extend(a.get("ufficio", "") for a in result.get("alternative", []))
    return " | ".join(names)


def test_interruzione_accettazione_ambulatoriale_va_a_sistemi_informativi():
    result = classify(TEXT)

    assert (result["ufficio_suggerito"] or "").startswith("I.5 - Sistema informativo")
    assert result["priorita"] == "Alta"
    assert result["score"] >= 75
    assert "UOC Servizi Tecnici e Patrimoniali" in _all_names(result)
    assert "UOC Sistemi Informativi" in " | ".join(
        u.get("unita", "") for u in result.get("unita_operative", [])
    )


def test_eventi_clinici_avversi_negati_non_generano_eventi_o_rischio_clinico():
    result = classify(TEXT, max_alternatives=8)
    names = _all_names(result)

    assert "I.18 - Attività di rappresentanza, eventi e patrocini" not in names
    assert "VIII.14 - Rischio clinico e sicurezza del paziente" not in names


def test_testo_dichiara_assenza_pii_e_scanner_non_blocca():
    pii = scan_pii(TEXT)

    assert not pii.has_pii
    assert pii.dati_sanitari == 0
