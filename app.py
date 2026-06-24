"""Octopus Local Protocol Router - dashboard Streamlit.

Avvio:
    streamlit run app.py

6 schermate: Home, Nuova pratica, Risultato, Archivio, Configurazione, Validazione UX.
Tutto in locale, niente rete.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import streamlit as st

from classifier import classify
from database import (confirm_classification, connect, init_db, insert_classification,
                      insert_document, insert_extracted_text, save_feedback)
from document_parser import detect_type, extract
from email_parser import parse_eml_bytes, parse_pasted_email
from export import export_csv, export_excel, export_json
from knowledge_loader import knowledge_status, load_knowledge_into_db
from ocr import is_tesseract_available, is_ocr_available, ocr_engine_name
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
    st.sidebar.metric("Strutture caricate", status["strutture"])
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
             "verso l'ufficio competente, basato sull'Atto Aziendale ULSS 9.")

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
    uploads_dir = project_path(SETTINGS["paths"]["uploads_dir"])
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved = uploads_dir / up.name
    saved.write_bytes(up.getbuffer())
    # Formati immagine e PDF scansionati → OCR
    _img_exts = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
    is_image = Path(saved).suffix.lower() in _img_exts
    is_pdf   = Path(saved).suffix.lower() == ".pdf"
    needs_ocr_msg = is_image or is_pdf

    if needs_ocr_msg:
        st.info("⏳ OCR in corso — elaborazione del documento scansionato…", icon="🔍")

    res = extract(saved)

    if needs_ocr_msg and res.ocr_used:
        st.success(f"✅ OCR completato ({res.extraction_method}) — {res.char_count} caratteri estratti.")
    elif needs_ocr_msg and not res.ocr_used and res.error:
        st.warning(f"⚠️ OCR non disponibile: {res.error}")

    _persist_and_classify(text=res.text, filename=up.name,
                          file_type=res.file_type,
                          path=str(saved),
                          oggetto=oggetto, mittente=mittente,
                          extraction_method=res.extraction_method,
                          ocr_used=res.ocr_used, error=res.error)


def _handle_eml_upload(eml) -> None:
    data = eml.getbuffer().tobytes()
    parsed = parse_eml_bytes(data)
    uploads_dir = project_path(SETTINGS["paths"]["uploads_dir"])
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved = uploads_dir / eml.name
    saved.write_bytes(data)
    composite = f"Oggetto: {parsed['subject']}\nDa: {parsed['from_addr']}\n\n{parsed['body_plain']}"
    _persist_and_classify(text=composite, filename=eml.name, file_type="email",
                          path=str(saved), oggetto=parsed["subject"],
                          mittente=parsed["from_addr"],
                          extraction_method="eml_parser", ocr_used=False, error=None,
                          email_meta=parsed)


def _handle_pasted_text(text: str, oggetto_hint: str) -> None:
    parsed = parse_pasted_email(text)
    composite = text
    oggetto = parsed["subject"] or oggetto_hint or text[:120]
    mittente = parsed["from_addr"]
    _persist_and_classify(text=composite, filename=None, file_type="text",
                          path=None, oggetto=oggetto, mittente=mittente,
                          extraction_method="pasted", ocr_used=False, error=None,
                          email_meta=parsed if parsed["from_addr"] or parsed["subject"] else None)


def _persist_and_classify(*, text: str, filename: str | None, file_type: str,
                          path: str | None, oggetto: str, mittente: str,
                          extraction_method: str, ocr_used: bool, error: str | None,
                          email_meta: dict | None = None,
                          pii_authorized: bool = False, anonymize: bool = False) -> None:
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

    pii = scan_pii(text) if gdpr_on else None
    pii_present = bool(pii and pii.has_pii)

    # argomenti per ri-eseguire l'elaborazione dai pulsanti del gate
    base_args = {
        "text": text, "filename": filename, "file_type": file_type, "path": path,
        "oggetto": oggetto, "mittente": mittente,
        "extraction_method": extraction_method, "ocr_used": ocr_used,
        "error": error, "email_meta": email_meta,
    }

    # GATE BLOCCANTE: solo se richiesto da config e non gia' autorizzato/anonimizzato
    if gdpr_on and block and pii_present and not pii_authorized and not anonymize:
        st.session_state["pii_gate"] = dict(base_args, elenco=pii.elenco_da_oscurare())
        st.session_state["last_classification"] = None
        return

    # Classifica
    result = classify(text)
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
            path=path,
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
    }
    st.session_state["last_classification"] = result
    st.session_state["last_classification_id"] = cls_id
    st.session_state["last_document_id"] = doc_id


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
    st.markdown(card_html("Ufficio suggerito", body), unsafe_allow_html=True)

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
    with st.expander("📚 Fonti Atto Aziendale", expanded=False):
        st.markdown(format_fonti(res.get("fonti", [])), unsafe_allow_html=True)

    # Co-routing
    co = res.get("co_routing", [])
    if co:
        st.markdown("**🔀 Co-routing suggerito**")
        for c in co:
            st.warning(f"**{c['ufficio']}** (score {c['score']}) — {c['motivo']}")

    # Alternative
    alts = res.get("alternative", [])
    if alts:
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
