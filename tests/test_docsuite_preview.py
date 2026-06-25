from pathlib import Path

from classifier import classify
from docsuite_preview import (
    build_docsuite_payload_preview,
    build_protocol_suggestion,
    export_docsuite_preview,
    validate_docsuite_readiness,
)


def test_docsuite_payload_is_dry_run_and_has_no_endpoint():
    result = classify(
        "Oggetto: Chiarimenti procedura di gara\n\n"
        "Operatore economico chiede chiarimenti di gara su disciplinare, "
        "capitolato e offerta tecnica."
    )
    suggestion = build_protocol_suggestion(
        text="Chiarimenti procedura di gara su disciplinare e capitolato.",
        result=result,
        metadata={"oggetto": "Chiarimenti procedura di gara", "file_type": "email"},
        source_id="TEST-DRY-RUN",
    )

    payload = build_docsuite_payload_preview(suggestion)

    assert payload["dry_run"] is True
    assert "endpoint" not in str(payload).lower()
    assert "base_url" not in str(payload).lower()


def test_gdpr_block_blocks_export(tmp_path):
    text = (
        "Oggetto: Test privacy\n\n"
        "Contiene [NOME_E_COGNOME_NON_OSCURATO] e "
        "[CODICE_FISCALE_NON_OSCURATO]."
    )
    suggestion = build_protocol_suggestion(
        text=text,
        result={
            "ufficio_suggerito": "",
            "score": 0,
            "priorita": "Non assegnare",
            "motivazione": "GDPR block",
            "unita_operative": [],
            "priorita_dettaglio": {"motivazione": "GDPR block", "parole_trovate": []},
        },
        metadata={"oggetto": "Test privacy", "file_type": "email"},
        source_id="TEST-GDPR-BLOCK",
    )

    paths = export_docsuite_preview(suggestion)

    assert suggestion.gdpr.blocked is True
    assert all(path is None for path in paths.values())
    assert any("Non esportare verso DocSuite" in w for w in validate_docsuite_readiness(suggestion))


def test_ascensore_preview_stays_technical_and_not_it_or_risk():
    text = (
        "Oggetto: Segnalazione malfunzionamento ascensori\n\n"
        "Si segnala il malfunzionamento di uno degli ascensori presso "
        "l'Ospedale di Villafranca di Verona. L'ascensore risulta fuori "
        "servizio, causando disagi a pazienti, visitatori e personale. "
        "Per persone con ridotta mobilita' si richiede verifica tecnica e "
        "ripristino della piena funzionalita'."
    )
    result = classify(text)
    suggestion = build_protocol_suggestion(
        text=text,
        result=result,
        metadata={"oggetto": "Segnalazione malfunzionamento ascensori", "file_type": "email"},
        source_id="TEST-ASCENSORE-PREVIEW",
    )

    assert len(suggestion.suggested_docsuite_subject) <= 180
    assert suggestion.classification.suggested_code == "VII.2"
    assert suggestion.functional_routing.primary_office == "UOC Servizi Tecnici e Patrimoniali"
    assert "Risk Management" not in suggestion.functional_routing.primary_office
    assert "Sistemi Informativi" not in suggestion.functional_routing.primary_office


def test_warning_reminds_title_to_sector_mapping_is_missing():
    result = classify("Istanza di accesso agli atti e pratica protocollata in attesa di riscontro.")
    suggestion = build_protocol_suggestion(
        text="Istanza di accesso agli atti e pratica protocollata in attesa di riscontro.",
        result=result,
        metadata={"oggetto": "Istanza accesso atti", "file_type": "email"},
        source_id="TEST-WARNING",
    )

    warnings = validate_docsuite_readiness(suggestion)

    assert any("Tabella titolo->settore" in warning for warning in warnings)
