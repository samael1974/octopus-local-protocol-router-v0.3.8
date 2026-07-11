"""Octopus Local Protocol Router - dashboard Streamlit.

Avvio:
    streamlit run app.py

6 schermate: Home, Nuova pratica, Risultato, Archivio, Configurazione, Validazione UX.
Tutto in locale, niente rete.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import streamlit as st

from classifier import classify
from database import (confirm_classification, connect, init_db, insert_classification,
                      insert_document, insert_extracted_text, save_feedback)
from document_parser import detect_type, extract
from docsuite_preview import (build_docsuite_payload_preview,
                              build_protocol_suggestion,
                              export_docsuite_preview,
                              validate_docsuite_readiness)
from email_parser import parse_eml_bytes, parse_pasted_email
from export import export_csv, export_excel, export_json
from incoming_mail_stress_tests import (
    BATCH_ID as INCOMING_MAIL_BATCH_ID,
    DATASET_PATH as INCOMING_MAIL_DATASET_PATH,
    RESULTS_CSV_PATH as INCOMING_MAIL_RESULTS_CSV_PATH,
    RESULTS_JSON_PATH as INCOMING_MAIL_RESULTS_JSON_PATH,
    ensure_incoming_mail_stress_file,
    load_incoming_mail_stress_results,
    load_incoming_mail_stress_tests,
    run_and_save_stress_tests as run_and_save_incoming_mail_stress_tests,
)
from knowledge_loader import knowledge_status, load_knowledge_into_db
from ocr import is_tesseract_available, is_ocr_available, ocr_engine_name
from stress_tests import (DATASET_PATH, RESULTS_CSV_PATH, RESULTS_JSON_PATH,
                          ensure_stress_tests_file, load_stress_test_results,
                          load_stress_tests, run_and_save_stress_tests)
from ux_helpers import (badge_priorita, badge_score, card_html, format_fonti,
                        highlight_keywords, progress_dot)
from utils import (anonymize_text, get_logger, load_app_settings, load_criticita,
                   project_path, scan_pii, sha256_text)

LOG = get_logger()
SETTINGS = load_app_settings()

st.set_page_config(
    page_title=SETTINGS["app"]["name"],
    page_icon="🐙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inizializzazione DB (idempotente)
init_db()


# ---------------------------------------------------------------------------
# Stato sessione
# ---------------------------------------------------------------------------

def _init_state() -> None:
    defaults = {
        "current_text": "",
        "current_metadata": {},
        "last_classification": None,
        "last_classification_id": None,
        "last_document_id": None,
        "page": SETTINGS["ui"].get("default_page", "Home"),
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)

_init_state()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

def render_sidebar() -> None:
    st.sidebar.title("🐙 Octopus")
    st.sidebar.caption(f"v{SETTINGS['app']['version']} - locale, offline")
    pages = ["Home", "Nuova pratica", "Risultato", "Archivio", "Configurazione", "Validazione UX"]
    page = st.sidebar.radio("Navigazione", pages, index=pages.index(st.session_state["page"]))
    st.session_state["page"] = page

    st.sidebar.divider()
    status = knowledge_status()
    st.sidebar.metric(load_app_settings().get("ui", {}).get("kb_unit_label", "Strutture caricate"), status["strutture"])
    st.sidebar.metric("Alias keyword", status["aliases"])
    if status["last_loaded"]:
        st.sidebar.caption(f"KB aggiornata: {status['last_loaded']}")

    _engine = ocr_engine_name()
    _ocr_labels = {
        "tesseract": "✅ Tesseract attivo",
        "easyocr":   "✅ EasyOCR attivo",
        "none":      "⚠️ non disponibile (modalità solo testo)",
    }
    st.sidebar.write(f"OCR: {_ocr_labels.get(_engine, '⚠️ non disponibile')}")

    st.sidebar.divider()
    st.sidebar.caption("Nessun dato esce dal tuo computer.")


# ---------------------------------------------------------------------------
# Pagine
# ---------------------------------------------------------------------------

def page_home() -> None:
    st.title("Octopus - Smistamento Protocollo")
    st.write("Supporto decisionale per lo smistamento di documenti, PEC, email "
             "verso il titolo/ufficio competente, basato sul Titolario di "
             "classificazione (delibera 581/2026) e sull'Atto Aziendale ULSS 9.")

    col1, col2, col3 = st.columns(3)
    with connect() as conn:
        n_pratiche = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        n_conf = conn.execute(
            "SELECT COUNT(*) FROM classifications WHERE ufficio_confermato IS NOT NULL"
        ).fetchone()[0]
        n_oggi = conn.execute(
            "SELECT COUNT(*) FROM documents WHERE date(created_at) = date('now')"
        ).fetchone()[0]
    col1.metric("Pratiche totali", n_pratiche)
    col2.metric("Confermate", n_conf)
    col3.metric("Oggi", n_oggi)

    st.divider()
    st.subheader("Ultime pratiche")
    with connect() as conn:
        rows = conn.execute(
            """SELECT d.id, d.filename, d.oggetto, c.ufficio_suggerito, c.priorita,
                      c.score, c.created_at, c.ufficio_confermato
                 FROM documents d
                 LEFT JOIN classifications c ON c.document_id = d.id
                 ORDER BY d.created_at DESC LIMIT 10"""
        ).fetchall()
    if not rows:
        st.info("Nessuna pratica ancora processata.")
    else:
        for r in rows:
            cols = st.columns([2, 3, 3, 1, 1, 2])
            cols[0].write(r["created_at"])
            cols[1].write(r["filename"] or r["oggetto"] or "(senza titolo)")
            cols[2].write(r["ufficio_suggerito"] or "—")
            cols[3].markdown(badge_priorita(r["priorita"] or "Bassa"), unsafe_allow_html=True)
            cols[4].write(f"Score {r['score'] or 0}")
            cols[5].write("✅ confermata" if r["ufficio_confermato"] else "in attesa")

    st.divider()
    if st.button("➕ Nuova pratica", type="primary", use_container_width=False):
        st.session_state["page"] = "Nuova pratica"
        st.rerun()


def page_nuova_pratica() -> None:
    st.title("Nuova pratica")
    st.markdown(progress_dot(1, 3) + "  Acquisizione → Analisi → Risultato",
                unsafe_allow_html=True)

    tabs = st.tabs(["📄 File", "✉️ Email/EML", "📝 Testo incollato"])

    # --- TAB FILE ---
    with tabs[0]:
        up = st.file_uploader(
            "Carica documento — PDF, DOCX, TXT o immagine scansionata (JPG, PNG, TIFF, BMP)",
            type=["pdf", "docx", "txt", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"],
            help="I file immagine e i PDF scansionati vengono elaborati automaticamente con OCR.",
        )
        oggetto = st.text_input("Oggetto (opzionale)", key="file_oggetto")
        mittente = st.text_input("Mittente (opzionale)", key="file_mittente")
        if up and st.button("Analizza file", type="primary", key="btn_file"):
            _handle_file_upload(up, oggetto=oggetto, mittente=mittente)
            st.session_state["page"] = "Risultato"
            st.rerun()

    # --- TAB EML ---
    with tabs[1]:
        eml = st.file_uploader("Carica file .eml", type=["eml"], key="eml_uploader")
        if eml and st.button("Analizza email (.eml)", type="primary", key="btn_eml"):
            _handle_eml_upload(eml)
            st.session_state["page"] = "Risultato"
            st.rerun()

    # --- TAB TESTO ---
    with tabs[2]:
        st.caption("Incolla l'oggetto e il corpo dell'email (oppure solo il testo).")
        txt = st.text_area("Testo da analizzare", height=260,
                           placeholder="Da: ...\nA: ...\nOggetto: ...\n\nCorpo del messaggio...")
        oggetto_t = st.text_input("Oggetto (opzionale, se non incluso sopra)", key="txt_oggetto")
        if txt and st.button("Analizza testo", type="primary", key="btn_txt"):
            _handle_pasted_text(txt, oggetto_hint=oggetto_t)
            st.session_state["page"] = "Risultato"
            st.rerun()


def _handle_file_upload(up, oggetto: str, mittente: str) -> None:
    original_bytes = up.getbuffer().tobytes()
    safe_name = Path(up.name).name
    # Formati immagine e PDF scansionati → OCR
    _img_exts = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
    suffix = Path(safe_name).suffix.lower()
    is_image = suffix in _img_exts
    is_pdf   = suffix == ".pdf"
    needs_ocr_msg = is_image or is_pdf

    if needs_ocr_msg:
        st.info("⏳ OCR in corso — elaborazione del documento scansionato…", icon="🔍")

    with tempfile.TemporaryDirectory(prefix="octopus_extract_") as tmpdir:
        transient_path = Path(tmpdir) / safe_name
        transient_path.write_bytes(original_bytes)
        res = extract(transient_path)

    if needs_ocr_msg and res.ocr_used:
        st.success(f"✅ OCR completato ({res.extraction_method}) — {res.char_count} caratteri estratti.")
    elif needs_ocr_msg and not res.ocr_used and res.error:
        st.warning(f"⚠️ OCR non disponibile: {res.error}")

    _persist_and_classify(text=res.text, filename=up.name,
                          file_type=res.file_type,
                          path=None,
                          oggetto=oggetto, mittente=mittente,
                          extraction_method=res.extraction_method,
                          ocr_used=res.ocr_used, error=res.error,
                          original_bytes=original_bytes,
                          original_filename=up.name)


def _handle_eml_upload(eml) -> None:
    data = eml.getbuffer().tobytes()
    parsed = parse_eml_bytes(data)
    composite = f"Oggetto: {parsed['subject']}\nDa: {parsed['from_addr']}\n\n{parsed['body_plain']}"
    _persist_and_classify(text=composite, filename=eml.name, file_type="email",
                          path=None, oggetto=parsed["subject"],
                          mittente=parsed["from_addr"],
                          extraction_method="eml_parser", ocr_used=False, error=None,
                          email_meta=parsed,
                          original_bytes=data,
                          original_filename=eml.name)


def _handle_pasted_text(text: str, oggetto_hint: str) -> None:
    parsed = parse_pasted_email(text)
    composite = text
    oggetto = parsed["subject"] or oggetto_hint or text[:120]
    mittente = parsed["from_addr"]
    _persist_and_classify(text=composite, filename=None, file_type="text",
                          path=None, oggetto=oggetto, mittente=mittente,
                          extraction_method="pasted", ocr_used=False, error=None,
                          email_meta=parsed if parsed["from_addr"] or parsed["subject"] else None)


def _save_original_after_privacy(filename: str | None, data: bytes | None) -> str | None:
    if not data:
        return None
    uploads_dir = project_path(SETTINGS["paths"]["uploads_dir"])
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename or "documento").name or "documento"
    target = uploads_dir / f"{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}_{safe_name}"
    target.write_bytes(data)
    return str(target)


def _anonymize_email_meta(email_meta: dict | None) -> dict | None:
    if not email_meta:
        return None
    sanitized = dict(email_meta)
    for key in ("from_addr", "to_addrs", "subject", "body_plain"):
        if sanitized.get(key):
            sanitized[key] = anonymize_text(str(sanitized[key]))
    return sanitized


def _persist_and_classify(*, text: str, filename: str | None, file_type: str,
                          path: str | None, oggetto: str, mittente: str,
                          extraction_method: str, ocr_used: bool, error: str | None,
                          email_meta: dict | None = None,
                          pii_authorized: bool = False, anonymize: bool = False,
                          original_bytes: bytes | None = None,
                          original_filename: str | None = None) -> None:
    if not text or len(text.strip()) < 5:
        st.error("Testo non disponibile o troppo breve per la classificazione.")
        if error:
            st.warning(f"Dettaglio: {error}")
        return

    # v0.3.2: controllo GDPR riattivato (configurabile in config/app_settings.json).
    #   gdpr_warning_enabled=true -> avviso NON bloccante (banner + elenco PII).
    #   block_on_pii=true         -> tripwire piena: l'elaborazione si ferma
    #                                finche' l'operatore non sceglie anonimizza/autorizza.
    privacy = load_app_settings().get("privacy", {})
    gdpr_on = bool(privacy.get("gdpr_warning_enabled", False))
    block = bool(privacy.get("block_on_pii", False))

    if anonymize:
        text = anonymize_text(text)
        oggetto = anonymize_text(oggetto)
        mittente = anonymize_text(mittente)
        email_meta = _anonymize_email_meta(email_meta)

    pii = scan_pii(text) if (gdpr_on or original_bytes is not None) else None
    pii_present = bool(gdpr_on and pii and pii.has_pii)
    pii_blocking = bool(pii and pii.has_identifying_pii)

    # argomenti per ri-eseguire l'elaborazione dai pulsanti del gate
    base_args = {
        "text": text, "filename": filename, "file_type": file_type, "path": path,
        "oggetto": oggetto, "mittente": mittente,
        "extraction_method": extraction_method, "ocr_used": ocr_used,
        "error": error, "email_meta": email_meta,
        "original_bytes": original_bytes,
        "original_filename": original_filename,
    }

    # GATE BLOCCANTE: solo se richiesto da config e non gia' autorizzato/anonimizzato
    if gdpr_on and block and pii_blocking and not pii_authorized and not anonymize:
        st.session_state["pii_gate"] = dict(base_args, elenco=pii.elenco_da_oscurare())
        st.session_state["last_classification"] = None
        return

    # Classifica
    result = classify(text)
    saved_path = None if anonymize else _save_original_after_privacy(original_filename or filename, original_bytes)
    st.session_state["last_pii"] = {
        "has_pii": pii_present,
        "elenco": pii.elenco_da_oscurare() if pii else [],
        "anonimizzato": anonymize,
        "args": base_args,
    }
    st.session_state.pop("pii_gate", None)

    # Persistenza
    with connect() as conn:
        doc_id = insert_document(
            conn,
            filename=filename or "pasted_text",
            file_type=file_type,
            path=saved_path or path,
            sha256=sha256_text(text),
            oggetto=oggetto,
            mittente=mittente,
            destinatario=None,
            status="processed",
            error_msg=error,
        )
        insert_extracted_text(conn, doc_id, text, extraction_method, ocr_used)
        if email_meta:
            conn.execute(
                """INSERT INTO emails (document_id, msg_id, from_addr, to_addrs,
                                       subject, date, body_plain, attachments_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (doc_id, email_meta.get("msg_id"), email_meta.get("from_addr"),
                 email_meta.get("to_addrs"), email_meta.get("subject"),
                 email_meta.get("date"), email_meta.get("body_plain"),
                 email_meta.get("attachments_count", 0)),
            )
        cls_id = insert_classification(conn, doc_id, result)

    st.session_state["current_text"] = text
    st.session_state["current_metadata"] = {
        "filename": filename, "oggetto": oggetto, "mittente": mittente,
        "file_type": file_type, "extraction_method": extraction_method,
        "ocr_used": ocr_used, "char_count": len(text),
        "original_saved": bool(saved_path),
    }
    st.session_state["last_classification"] = result
    st.session_state["last_classification_id"] = cls_id
    st.session_state["last_document_id"] = doc_id


def _render_docsuite_subject(text: str, res: dict, meta: dict) -> None:
    pii_info = st.session_state.get("last_pii") or {}
    source_id = str(st.session_state.get("last_document_id") or sha256_text(text or "")[:16])
    suggestion = build_protocol_suggestion(
        text=text,
        result=res,
        metadata={**meta, "document_id": st.session_state.get("last_document_id")},
        pii_info=pii_info,
        source_id=source_id,
    )
    warnings = validate_docsuite_readiness(suggestion)
    payload = build_docsuite_payload_preview(suggestion)

    with st.container(border=True):
        st.subheader("DocSuite Preview")
        st.info(
            "La classificazione archivistica non equivale automaticamente all'ufficio "
            "competente. Verificare in DocSuite eventuale tabella titolo->settore."
        )
        st.text_area(
            "Oggetto suggerito per DocSuite",
            suggestion.suggested_docsuite_subject,
            height=80,
            key="docsuite_subject",
        )
        cols = st.columns(4)
        cols[0].metric("Codice", suggestion.classification.suggested_code or "Da verificare")
        cols[1].metric("Confidenza", f"{suggestion.classification.confidence}/100")
        cols[2].metric("Stato", suggestion.classification.status)
        cols[3].metric("Priorita'", suggestion.priority.level)
        st.caption(f"Titolo: {suggestion.classification.suggested_title or 'Da verificare'}")
        st.caption(f"Livello: {suggestion.classification.level}")

        rcols = st.columns([2, 1, 1])
        rcols[0].write(f"**Routing principale:** {suggestion.functional_routing.primary_office or 'Da verificare'}")
        rcols[1].write(f"Score: {suggestion.functional_routing.primary_score}")
        rcols[2].write(f"Stato: {suggestion.functional_routing.routing_status}")
        if suggestion.functional_routing.secondary_offices:
            with st.expander("Co-routing / conoscenza", expanded=False):
                for office in suggestion.functional_routing.secondary_offices:
                    st.write(
                        f"- **{office.office}** ({office.score}) - "
                        f"{office.routing_type}: {office.reason}"
                    )

        st.markdown("**Fascicolazione**")
        fasc = suggestion.docsuite_preview.fascicle_hint
        st.caption(
            f"Hint: {'suggerito' if fasc.suggested else 'non suggerito'} - "
            f"tipo {fasc.fascicle_type_hint}; {fasc.reason}"
        )
        st.markdown("**Conservazione**")
        st.caption(
            "La conservazione digitale resta gestita da DocSuite/BiblosDS/conservatore. "
            "Octopus non effettua versamento in conservazione."
        )

        if warnings:
            with st.expander("Warning DocSuite", expanded=True):
                for warning in warnings:
                    st.warning(warning)

        copy_cols = st.columns(3)
        copy_cols[0].text_area("Copia classificazione", suggestion.classification.suggested_title, height=70)
        copy_cols[1].text_area("Copia routing", suggestion.functional_routing.primary_office, height=70)
        copy_cols[2].text_area("Copia priorita'", suggestion.priority.level, height=70)

        export_cols = st.columns(2)
        if export_cols[0].button("Esporta JSON preview", key="docsuite_export_json"):
            paths = export_docsuite_preview(suggestion)
            if paths["json"] is None:
                st.error("Export bloccato: oscurare i dati personali prima di esportare.")
            else:
                st.success(f"JSON preview: `{paths['json']}`")
        if export_cols[1].button("Esporta CSV preview", key="docsuite_export_csv"):
            paths = export_docsuite_preview(suggestion)
            if paths["csv"] is None:
                st.error("Export bloccato: oscurare i dati personali prima di esportare.")
            else:
                st.success(f"CSV preview: `{paths['csv']}`")
        with st.expander("Payload DRY-RUN", expanded=False):
            st.json(payload)


def page_risultato() -> None:
    st.title("Risultato analisi")
    st.markdown(progress_dot(3, 3), unsafe_allow_html=True)

    # GDPR - gate bloccante (attivo solo con privacy.block_on_pii=true)
    gate = st.session_state.get("pii_gate")
    if gate:
        st.warning("\U0001F512 Rilevati dati personali nel documento "
                   "(modalita' blocco GDPR attiva): scegli come procedere.")
        if gate.get("elenco"):
            st.write("**Elementi da oscurare (art. 9/dati personali):**")
            for e in gate["elenco"]:
                st.write(f"- {e}")
        st.caption("Se anonimizzi, la classificazione avviene sul testo mascherato "
                   "e l'originale non viene salvato.")
        args = {k: v for k, v in gate.items() if k != "elenco"}
        c1, c2 = st.columns(2)
        if c1.button("\U0001F6E1\uFE0F Elabora versione anonimizzata", type="primary", key="gate_anon"):
            _persist_and_classify(**args, anonymize=True)
            st.rerun()
        if c2.button("\u26A0\uFE0F Autorizza ed elabora in chiaro", key="gate_auth"):
            _persist_and_classify(**args, pii_authorized=True)
            st.rerun()
        return

    res = st.session_state.get("last_classification")
    meta = st.session_state.get("current_metadata") or {}
    if not res:
        st.info("Nessuna analisi disponibile. Vai a **Nuova pratica** per iniziare.")
        if st.button("➕ Nuova pratica"):
            st.session_state["page"] = "Nuova pratica"
            st.rerun()
        return

    # Sintesi documento
    st.subheader("Documento")
    cols = st.columns(4)
    cols[0].write(f"**File**: {meta.get('filename') or '—'}")
    cols[1].write(f"**Oggetto**: {meta.get('oggetto') or '—'}")
    cols[2].write(f"**Mittente**: {meta.get('mittente') or '—'}")
    cols[3].write(f"**Tipo**: {meta.get('file_type', '—')} ({meta.get('char_count',0)} char)")

    # GDPR - avviso NON bloccante + azione di anonimizzazione
    pii_info = st.session_state.get("last_pii") or {}
    if pii_info.get("has_pii") and not pii_info.get("anonimizzato"):
        st.warning("\U0001F512 Attenzione GDPR: il documento contiene dati personali.")
        if pii_info.get("elenco"):
            st.write("Da oscurare prima di inoltrare: " + "; ".join(pii_info["elenco"]))
        if st.button("\U0001F6E1\uFE0F Rielabora versione anonimizzata", key="anon_nonblock"):
            _persist_and_classify(**pii_info["args"], anonymize=True)
            st.rerun()
    elif pii_info.get("anonimizzato"):
        st.success("\U0001F6E1\uFE0F Documento elaborato in versione anonimizzata (PII mascherate).")

    st.divider()

    # Card principale
    ufficio = res.get("ufficio_suggerito") or "— nessuno —"
    score = int(res.get("score", 0))
    priorita = res.get("priorita", "Bassa")
    email = res.get("email") or ""
    tipologia = res.get("tipologia") or ""

    body = (
        f"<div style='font-size:1.05rem'>"
        f"<strong>{ufficio}</strong> &nbsp; <em>{tipologia}</em><br>"
        f"{badge_score(score)} &nbsp; {badge_priorita(priorita)}"
        f"</div>"
        + (f"<div style='margin-top:8px;color:#555;'>📧 {email}</div>" if email else "")
    )
    _target_label = load_app_settings().get("ui", {}).get("target_label", "Ufficio suggerito")
    st.markdown(card_html(_target_label, body), unsafe_allow_html=True)

    # Secondo livello: U.O./uffici da Atto Aziendale
    units = res.get("unita_operative", [])
    if units:
        st.markdown("**Unita' operativa / ufficio di pertinenza**")
        primary_unit = units[0]
        unit_email = primary_unit.get("email") or ""
        st.success(
            f"**{primary_unit.get('unita')}** "
            f"(score {primary_unit.get('score')}) - {primary_unit.get('motivo')}"
        )
        if unit_email:
            st.caption(f"Email: {unit_email}")
        if len(units) > 1:
            with st.expander(f"Altre unita' operative possibili ({len(units) - 1})", expanded=False):
                for unit in units[1:]:
                    st.write(
                        f"- **{unit.get('unita')}** "
                        f"(score {unit.get('score')}) - {unit.get('motivo')}"
                    )
        st.caption(primary_unit.get("source_note", ""))

    _render_docsuite_subject(st.session_state.get("current_text", ""), res, meta)

    # Motivazione
    st.markdown("**Motivazione**")
    st.write(res.get("motivazione", ""))

    # Priorità + criticità
    prio_d = res.get("priorita_dettaglio", {})
    if prio_d:
        with st.expander("🚦 Priorità e criticità - dettaglio", expanded=False):
            st.write(prio_d.get("motivazione", ""))
            if prio_d.get("parole_trovate"):
                st.write("Parole-spia trovate:", ", ".join(prio_d["parole_trovate"][:10]))
            st.info(prio_d.get("suggerimento_operativo", ""))

    # Keyword + testo evidenziato
    kws = res.get("keyword_rilevanti", [])
    with st.expander(f"🔑 Keyword trovate ({len(kws)})", expanded=False):
        for kw in kws[:30]:
            st.write(
                f"- **{kw.get('keyword')}** "
                f"({kw.get('source')}, conf. {kw.get('confidence', 0):.2f}) "
                f"→ _{kw.get('struttura_nome','')}_"
            )

    with st.expander("📜 Anteprima testo (con evidenziazioni)", expanded=False):
        preview_chars = SETTINGS["ui"].get("results_preview_chars", 500)
        text = st.session_state.get("current_text", "")
        html = highlight_keywords(text, [k["keyword"] for k in kws], max_chars=preview_chars)
        st.markdown(html, unsafe_allow_html=True)
        if len(text) > preview_chars:
            with st.expander("Mostra testo completo", expanded=False):
                st.text(text)

    # Fonti
    with st.expander("📚 Fonti", expanded=False):
        st.markdown(format_fonti(res.get("fonti", [])), unsafe_allow_html=True)

    # Co-routing (disattivabile da config: ui.show_co_routing = false)
    co = res.get("co_routing", [])
    if co and SETTINGS["ui"].get("show_co_routing", True):
        st.markdown("**🔀 Co-routing suggerito**")
        for c in co:
            st.warning(f"**{c['ufficio']}** (score {c['score']}) — {c['motivo']}")

    # Alternative (disattivabile da config: ui.show_alternatives = false)
    alts = res.get("alternative", [])
    if alts and SETTINGS["ui"].get("show_alternatives", True):
        with st.expander(f"🔁 Alternative escluse ({len(alts)})", expanded=False):
            for a in alts:
                st.write(f"- **{a['ufficio']}** (score {a['score']}) — {a['motivo_esclusione']}")

    st.divider()

    # Azioni operatore
    st.subheader("Azione")
    action_cols = st.columns(3)
    if action_cols[0].button("✅ Conferma e salva", type="primary", use_container_width=True):
        with connect() as conn:
            confirm_classification(
                conn, st.session_state["last_classification_id"],
                ufficio_confermato=ufficio,
                note="Suggerimento confermato dall'operatore.",
                operatore=SETTINGS["app"].get("operatore_default", "operatore"),
            )
            save_feedback(conn, st.session_state["last_classification_id"],
                          corretto=True, motivo=None,
                          operatore=SETTINGS["app"].get("operatore_default", "operatore"))
        st.success(f"Pratica confermata su {ufficio}.")

    with action_cols[1].popover("✏️ Correggi ufficio"):
        with connect() as conn:
            rows = conn.execute(
                "SELECT denominazione FROM knowledge_structures ORDER BY denominazione"
            ).fetchall()
        scelta = st.selectbox("Ufficio corretto", [r[0] for r in rows], key="correzione_ufficio")
        motivo = st.text_area("Motivo della correzione", key="correzione_motivo")
        if st.button("Salva correzione", key="btn_save_corr"):
            with connect() as conn:
                confirm_classification(
                    conn, st.session_state["last_classification_id"],
                    ufficio_confermato=scelta, note=motivo,
                    operatore=SETTINGS["app"].get("operatore_default", "operatore"),
                )
                save_feedback(conn, st.session_state["last_classification_id"],
                              corretto=False, motivo=motivo,
                              operatore=SETTINGS["app"].get("operatore_default", "operatore"))
            st.success(f"Correzione registrata: {scelta}.")

    if action_cols[2].button("📥 Esporta tutte (CSV)", use_container_width=True):
        path = export_csv()
        st.success(f"Esportato: `{path}`")

    st.divider()
    if st.button("➕ Processa prossimo documento", use_container_width=False):
        # Pulisce lo stato e torna alla pagina di input
        st.session_state["current_text"] = ""
        st.session_state["current_metadata"] = {}
        st.session_state["last_classification"] = None
        st.session_state["last_classification_id"] = None
        st.session_state["last_document_id"] = None
        st.session_state["page"] = "Nuova pratica"
        st.rerun()


def page_archivio() -> None:
    st.title("Archivio pratiche")
    cols = st.columns([2, 2, 2, 2])
    with cols[0]:
        q = st.text_input("Ricerca testo (full-text)")
    with cols[1]:
        prio = st.selectbox("Priorità", ["", "Alta", "Media", "Bassa"])
    with cols[2]:
        data_da = st.date_input("Da", value=None, format="YYYY-MM-DD")
    with cols[3]:
        data_a = st.date_input("A", value=None, format="YYYY-MM-DD")

    sql = """
        SELECT d.id, d.created_at, d.filename, d.oggetto, d.mittente,
               c.ufficio_suggerito, c.ufficio_confermato, c.priorita, c.score
          FROM documents d
          LEFT JOIN classifications c ON c.document_id = d.id
    """
    where = []
    params: list = []
    if prio:
        where.append("c.priorita = ?"); params.append(prio)
    if data_da:
        where.append("date(d.created_at) >= ?"); params.append(str(data_da))
    if data_a:
        where.append("date(d.created_at) <= ?"); params.append(str(data_a))
    if q:
        # ricerca full-text su extracted_texts_fts se disponibile, altrimenti LIKE
        try:
            with connect() as conn:
                conn.execute("SELECT 1 FROM extracted_texts_fts LIMIT 1")
            where.append("d.id IN (SELECT document_id FROM extracted_texts WHERE id IN "
                         "(SELECT rowid FROM extracted_texts_fts WHERE extracted_texts_fts MATCH ?))")
            # Wrappa tra virgolette per evitare crash con operatori FTS5 speciali
            params.append(f'"{q}"')
        except sqlite3.OperationalError:
            where.append("(d.oggetto LIKE ? OR d.mittente LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY d.created_at DESC LIMIT 200"

    with connect() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()

    st.write(f"**{len(rows)}** risultati")
    for r in rows:
        with st.container(border=True):
            cols = st.columns([3, 4, 3, 1, 2])
            cols[0].write(f"#{r['id']} - {r['created_at']}")
            cols[1].write(r["filename"] or r["oggetto"] or "(senza titolo)")
            cols[2].write(r["ufficio_confermato"] or r["ufficio_suggerito"] or "—")
            cols[3].markdown(badge_priorita(r["priorita"] or "Bassa"), unsafe_allow_html=True)
            cols[4].write(f"Score {r['score'] or 0}")

    st.divider()
    st.subheader("Esportazione")
    fcols = st.columns(3)
    if fcols[0].button("📥 Esporta CSV"):
        st.success(f"CSV: `{export_csv()}`")
    if fcols[1].button("📊 Esporta Excel"):
        st.success(f"Excel: `{export_excel()}`")
    if fcols[2].button("🧾 Esporta JSON"):
        st.success(f"JSON: `{export_json()}`")


def page_configurazione() -> None:
    st.title("Configurazione")
    st.caption("Le modifiche su `config/*.json` richiedono riavvio. Le modifiche al DB sono immediate.")

    st.subheader("Stato sistema")
    cols = st.columns(3)
    _eng = ocr_engine_name()
    cols[0].write(f"Motore OCR: **{_eng}** {'✅' if _eng != 'none' else '❌'}")
    cols[1].write(f"Path Tesseract: `{SETTINGS['ocr'].get('tesseract_cmd') or '(PATH sistema)'}`")
    cols[2].write(f"Soglia fuzzy: {SETTINGS['matching']['fuzzy_threshold']}")

    st.divider()
    st.subheader("Knowledge base")
    st.json(knowledge_status())
    if st.button("🔄 Ricarica knowledge dai file MD"):
        stats = load_knowledge_into_db(reset=True)
        st.success(f"Caricate {stats['strutture']} strutture e {stats['aliases']} alias.")

    st.divider()
    st.subheader("Criticità (sola lettura - modifica `config/criticita.json`)")
    st.json(load_criticita())

    st.divider()
    st.subheader("Manutenzione")
    danger = st.expander("⚠️ Operazioni distruttive", expanded=False)
    with danger:
        st.warning("⚠️ Questa operazione è irreversibile e cancella tutto l'archivio.")
        conferma_delete = st.text_input(
            "Digita **ELIMINA** per confermare la cancellazione di tutte le pratiche",
            key="conferma_delete_input"
        )
        if st.button("Elimina TUTTE le pratiche (mantiene knowledge)", type="primary"):
            if conferma_delete.strip() == "ELIMINA":
                with connect() as conn:
                    conn.execute("DELETE FROM keywords_found")
                    conn.execute("DELETE FROM routing_feedback")
                    conn.execute("DELETE FROM classifications")
                    conn.execute("DELETE FROM emails")
                    conn.execute("DELETE FROM extracted_texts")
                    conn.execute("DELETE FROM documents")
                    conn.execute("DELETE FROM audit_log")
                st.warning("Tutte le pratiche eliminate.")
            else:
                st.error("Testo di conferma non corretto. Digita esattamente ELIMINA.")


def page_validazione_ux() -> None:
    st.title("Validazione UX")
    st.caption("Spazio per raccogliere il feedback degli operatori sul processo decisionale.")
    _render_stress_test_protocollo()
    st.divider()
    _render_incoming_mail_stress_test_batch02()
    st.divider()

    with connect() as conn:
        rows = conn.execute(
            """SELECT rf.id, rf.created_at, rf.suggerimento_corretto, rf.motivo_correzione,
                      c.ufficio_suggerito, c.ufficio_confermato, c.score
                 FROM routing_feedback rf
                 LEFT JOIN classifications c ON c.id = rf.classification_id
                 ORDER BY rf.created_at DESC LIMIT 200"""
        ).fetchall()
    if not rows:
        st.info("Nessun feedback registrato.")
        return
    n_ok = sum(1 for r in rows if r["suggerimento_corretto"])
    st.metric("Suggerimenti corretti / totali", f"{n_ok}/{len(rows)}")
    st.write(f"Accuratezza apparente: **{n_ok*100/len(rows):.1f}%**")
    st.divider()
    for r in rows[:50]:
        ok = "✅" if r["suggerimento_corretto"] else "✏️"
        st.write(f"{ok} **{r['created_at']}** - suggerito: _{r['ufficio_suggerito']}_ → "
                 f"confermato: _{r['ufficio_confermato']}_ (score {r['score'] or 0})")
        if r["motivo_correzione"]:
            st.caption(f"Motivo: {r['motivo_correzione']}")


def _render_stress_test_protocollo() -> None:
    st.subheader("Stress test protocollo")
    st.caption("Batteria locale di casi mail sintetici, persistente e rieseguibile.")

    actions = st.columns([1, 1, 2])
    if actions[0].button("Carica stress test", key="btn_load_stress_tests"):
        ensure_stress_tests_file()
        st.session_state["stress_tests_loaded"] = load_stress_tests()
        st.success(f"Stress test caricati: {len(st.session_state['stress_tests_loaded'])}")

    if actions[1].button("Esegui stress test", type="primary", key="btn_run_stress_tests"):
        with st.spinner("Esecuzione stress test in corso..."):
            payload = run_and_save_stress_tests()
        st.session_state["stress_tests_loaded"] = load_stress_tests()
        st.session_state["stress_tests_results"] = payload
        s = payload["summary"]
        st.success(
            f"Esecuzione completata: {s['pass']} PASS, "
            f"{s['fail']} FAIL, {s['da_verificare']} DA VERIFICARE."
        )

    tests = st.session_state.get("stress_tests_loaded")
    if tests is None:
        try:
            tests = load_stress_tests()
        except Exception as exc:
            st.error(f"Stress test non caricabili: {exc}")
            return

    payload = st.session_state.get("stress_tests_results") or load_stress_test_results()
    results = payload.get("results", []) if payload else []
    by_id = {row.get("id"): row for row in results}

    st.caption(f"Dataset: `{DATASET_PATH}`")
    if payload:
        st.caption(f"Risultati: `{RESULTS_JSON_PATH}` - CSV: `{RESULTS_CSV_PATH}`")

    table = []
    for test in tests:
        row = by_id.get(test.get("id"), {})
        table.append({
            "ID": test.get("id"),
            "Oggetto": test.get("oggetto"),
            "Titolo atteso": test.get("expected_title"),
            "Priorita' attesa": test.get("expected_priority"),
            "Score minimo": test.get("expected_score_min"),
            "Stato esecuzione": row.get("status", "Non eseguito"),
        })
    st.dataframe(table, use_container_width=True, hide_index=True)

    if not payload:
        return

    summary = payload.get("summary", {})
    cols = st.columns(4)
    cols[0].metric("Totale", summary.get("total", 0))
    cols[1].metric("PASS", summary.get("pass", 0))
    cols[2].metric("FAIL", summary.get("fail", 0))
    cols[3].metric("DA VERIFICARE", summary.get("da_verificare", 0))

    details = []
    for row in results:
        details.append({
            "ID": row.get("id"),
            "Stato": row.get("status"),
            "Titolo atteso": row.get("expected_title"),
            "Titolo ottenuto": row.get("actual_title"),
            "Priorita' attesa": row.get("expected_priority"),
            "Priorita' ottenuta": row.get("actual_priority"),
            "Score ottenuto": row.get("actual_score"),
            "Motivazione": row.get("reason"),
        })
    with st.expander("Dettaglio risultati stress test", expanded=True):
        st.dataframe(details, use_container_width=True, hide_index=True)


def _render_incoming_mail_stress_test_batch02() -> None:
    st.subheader("Stress test email in arrivo - batch 02")
    st.caption("Dataset separato per classificazione, routing, GDPR e DocSuite Preview.")

    actions = st.columns([1, 1, 2])
    if actions[0].button("Carica batch 02", key="btn_load_incoming_mail_batch02"):
        ensure_incoming_mail_stress_file()
        st.session_state["incoming_mail_batch02_loaded"] = load_incoming_mail_stress_tests()
        st.success(
            f"Batch caricato: {len(st.session_state['incoming_mail_batch02_loaded'])} test "
            f"({INCOMING_MAIL_BATCH_ID})."
        )

    if actions[1].button("Esegui batch 02", type="primary", key="btn_run_incoming_mail_batch02"):
        with st.spinner("Esecuzione batch email in arrivo..."):
            payload = run_and_save_incoming_mail_stress_tests(batch=INCOMING_MAIL_BATCH_ID)
        st.session_state["incoming_mail_batch02_loaded"] = load_incoming_mail_stress_tests()
        st.session_state["incoming_mail_batch02_results"] = payload
        s = payload["summary"]
        st.success(
            f"Esecuzione completata: {s['pass']} PASS, "
            f"{s['fail']} FAIL, {s['da_verificare']} DA VERIFICARE."
        )

    try:
        tests = st.session_state.get("incoming_mail_batch02_loaded") or load_incoming_mail_stress_tests()
    except Exception as exc:
        st.error(f"Batch 02 non caricabile: {exc}")
        return

    payload = st.session_state.get("incoming_mail_batch02_results") or load_incoming_mail_stress_results()
    results = payload.get("results", []) if payload else []
    by_id = {row.get("id"): row for row in results}

    st.caption(f"Dataset: `{INCOMING_MAIL_DATASET_PATH}`")
    if payload:
        st.caption(
            f"Risultati: `{INCOMING_MAIL_RESULTS_JSON_PATH}` - CSV: `{INCOMING_MAIL_RESULTS_CSV_PATH}`"
        )

    table = []
    for test in tests:
        row = by_id.get(test.get("id"), {})
        table.append({
            "ID": test.get("id"),
            "Oggetto": test.get("oggetto"),
            "Titolo atteso": test.get("expected_title"),
            "Routing atteso": (test.get("expected_routing") or {}).get("primary_office"),
            "Priorita' attesa": test.get("expected_priority"),
            "Stato": row.get("status", "Non eseguito"),
        })
    st.dataframe(table, use_container_width=True, hide_index=True)

    if not payload:
        return

    summary = payload.get("summary", {})
    cols = st.columns(4)
    cols[0].metric("Totale", summary.get("total", 0))
    cols[1].metric("PASS", summary.get("pass", 0))
    cols[2].metric("FAIL", summary.get("fail", 0))
    cols[3].metric("DA VERIFICARE", summary.get("da_verificare", 0))

    details = []
    for row in results:
        details.append({
            "ID": row.get("id"),
            "Stato": row.get("status"),
            "Titolo atteso": row.get("expected_title"),
            "Titolo ottenuto": row.get("actual_title"),
            "Routing atteso": row.get("expected_routing"),
            "Routing ottenuto": row.get("actual_routing"),
            "Priorita' attesa": row.get("expected_priority"),
            "Priorita' ottenuta": row.get("actual_priority"),
            "GDPR atteso": row.get("expected_gdpr_block"),
            "GDPR ottenuto": row.get("actual_gdpr_block"),
            "Oggetto DocSuite": row.get("actual_docsuite_subject"),
            "Motivazione": row.get("reason"),
        })
    with st.expander("Dettaglio risultati batch 02", expanded=True):
        st.dataframe(details, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

PAGES = {
    "Home": page_home,
    "Nuova pratica": page_nuova_pratica,
    "Risultato": page_risultato,
    "Archivio": page_archivio,
    "Configurazione": page_configurazione,
    "Validazione UX": page_validazione_ux,
}


def main() -> None:
    render_sidebar()
    page_fn = PAGES.get(st.session_state["page"], page_home)
    page_fn()


if __name__ == "__main__":
    main()
