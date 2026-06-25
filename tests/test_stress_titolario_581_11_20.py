"""Stress test operativi 11-20 su titolario 581/2026."""

from classifier import classify


def _names(result):
    out = [result.get("ufficio_suggerito") or ""]
    out.extend(c.get("ufficio", "") for c in result.get("co_routing", []))
    out.extend(a.get("ufficio", "") for a in result.get("alternative", []))
    return " | ".join(out)


def test_11_tirocinio_formativo_va_a_formazione():
    result = classify(
        "Richiesta attivazione convenzione per tirocinio formativo universitario. "
        "Un ente universitario chiede informazioni sulla procedura per attivare "
        "una convenzione di tirocinio curricolare, modulistica, referenti e "
        "percorso autorizzativo interno."
    )

    assert (result["ufficio_suggerito"] or "").startswith("IV.14 - Formazione")
    assert "tirocinio_formazione_rule" in result["score_breakdown"]


def test_12_dpi_rischio_biologico_va_a_sicurezza_ambienti():
    result = classify(
        "Segnalazione carenza DPI in attivita con rischio biologico. La dotazione "
        "di dispositivi di protezione individuale non risulta sufficiente. Si "
        "chiede verifica urgente su disponibilita DPI, distribuzione, prevenzione "
        "e sicurezza operatori."
    )

    assert (result["ufficio_suggerito"] or "").startswith("VII.3 - Sicurezza")
    assert result["priorita"] == "Alta"
    assert "VI.6 - Acquisizione di beni sanitari" in _names(result)


def test_14_campagna_screening_va_a_comunicazione_con_screening():
    result = classify(
        "Richiesta collaborazione per campagna informativa su screening oncologici. "
        "Si chiede uso del logo aziendale, verifica dei contenuti informativi, "
        "pubblicazione sui canali istituzionali e raccordo con programmi di screening."
    )

    assert (result["ufficio_suggerito"] or "").startswith("I.20 - Comunicazione")
    assert "XII.3 - Prevenzione delle malattie non infettive e screening" in _names(result)


def test_15_odore_allevamento_ambiguo_non_forza():
    result = classify(
        "Segnalazione odori persistenti da allevamento vicino ad area abitata. "
        "Il caso presenta possibile sovrapposizione tra sanita pubblica "
        "veterinaria, igiene pubblica e competenze ambientali esterne. "
        "La competenza principale non e chiara e si chiede di evitare un routing forzato."
    )

    assert result["ufficio_suggerito"] is None
    assert result["score"] == 0


def test_16_pagamento_fattura_va_a_uscite():
    result = classify(
        "Sollecito pagamento fattura per fornitura di materiale sanitario. "
        "Il contenuto riguarda mancato pagamento, stato della liquidazione, "
        "ciclo passivo e verifica della fornitura."
    )

    assert (result["ufficio_suggerito"] or "").startswith("V.2 - Uscite")
    assert "VI.6 - Acquisizione di beni sanitari" in _names(result)


def test_17_destinatari_email_visibili_va_a_privacy():
    result = classify(
        "Possibile invio email massivo con destinatari visibili. Si chiede come "
        "procedere per possibile violazione della riservatezza e corretto "
        "instradamento verso privacy, sicurezza informatica e comunicazioni."
    )

    assert (result["ufficio_suggerito"] or "").startswith("I.7 - Protezione")
    assert "privacy_destinatari_email_rule" in result["score_breakdown"]


def test_20_accessibilita_sito_va_a_comunicazione_con_informatica():
    result = classify(
        "Richiesta supporto per accessibilita sito web aziendale. Difficolta "
        "nell'utilizzo delle pagine del sito istituzionale da parte di persone "
        "con disabilita visiva, accessibilita digitale e servizi digitali."
    )

    assert (result["ufficio_suggerito"] or "").startswith("I.20 - Comunicazione")
    assert "I.6 - Sistema informatico e telematico" in _names(result)

