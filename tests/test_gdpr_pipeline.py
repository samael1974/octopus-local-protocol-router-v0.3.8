"""Test della pipeline GDPR-first: rilevazione PII, nomi di persona,
anonimizzazione. Spec OCTOPUS v3.4: il controllo PII precede SEMPRE la
classificazione; con block_on_pii=true l'elaborazione si ferma finché
l'operatore non sceglie anonimizzazione o autorizzazione esplicita.
"""

from utils import anonymize_text, scan_pii


def test_cf_rilevato():
    s = scan_pii("Il paziente con CF RSSMRA80A01H501U richiede copia cartella.")
    assert s.codici_fiscali == 1
    assert s.has_pii


def test_nome_dopo_titolo_rilevato():
    s = scan_pii("Si trasmette istanza del Sig. Mario Rossi per accesso agli atti.")
    assert s.nomi_persona >= 1
    assert s.has_pii


def test_nome_in_firma_rilevato():
    s = scan_pii("Chiedo informazioni sull'orario.\n\nCordiali saluti, Anna Bianchi")
    assert s.nomi_persona >= 1


def test_testo_istituzionale_senza_falsi_positivi():
    # Nomi di strutture/uffici NON devono essere scambiati per persone.
    s = scan_pii("La Direzione Generale trasmette alla UOC Affari Generali la "
                 "delibera per il Dipartimento di Prevenzione e il Distretto 2.")
    assert s.nomi_persona == 0
    assert not s.has_pii


def test_email_istituzionale_non_conta():
    s = scan_pii("Inviare riscontro a protocollo@aulss9.veneto.it entro 30 giorni.")
    assert s.email_non_istituzionali == 0


def test_email_personale_conta():
    s = scan_pii("Risposta richiesta a mario.rossi@gmail.com")
    assert s.email_non_istituzionali == 1
    assert s.has_pii


def test_anonymize_maschera_cf_e_nome():
    t = ("Istanza del Sig. Mario Rossi, CF RSSMRA80A01H501U, "
         "tel 3331234567, email mario.rossi@gmail.com.")
    out = anonymize_text(t)
    assert "RSSMRA80A01H501U" not in out
    assert "Mario Rossi" not in out
    assert "3331234567" not in out
    assert "mario.rossi@gmail.com" not in out
    assert "[CF_OSCURATO]" in out
    assert "[NOME_OSCURATO]" in out


def test_anonymize_preserva_email_istituzionale():
    t = "Inviare a protocollo@aulss9.veneto.it copia per conoscenza."
    out = anonymize_text(t)
    assert "protocollo@aulss9.veneto.it" in out


def test_anonymize_preserva_contenuto_routing():
    # Il testo anonimizzato deve restare classificabile: le keyword di
    # smistamento non vengono toccate.
    t = ("Il Sig. Mario Rossi chiede accesso agli atti del protocollo "
         "aziendale, CF RSSMRA80A01H501U.")
    out = anonymize_text(t)
    assert "accesso agli atti" in out
    assert "protocollo" in out


def test_elenco_da_oscurare():
    s = scan_pii("Sig. Mario Rossi, CF RSSMRA80A01H501U")
    elenco = s.elenco_da_oscurare()
    assert any("codice" in e for e in elenco)
    assert any("nome" in e for e in elenco)
