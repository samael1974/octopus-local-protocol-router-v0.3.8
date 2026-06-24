# DATA_MODEL — Octopus Local Protocol Router

## 1. ER concettuale

```
knowledge_structures (1) ──< (N) knowledge_aliases
documents (1) ──< (1..N) extracted_texts
documents (1) ──< (0..1) emails
documents (1) ──< (0..N) classifications
classifications (1) ──< (N) keywords_found
classifications (1) ──< (0..N) routing_feedback
audit_log (sganciato, append-only)
```

## 2. Tabelle

### `knowledge_structures` — popolata da AttoAziendale_*.md
| Campo                | Tipo    | Note                                             |
| -------------------- | ------- | ------------------------------------------------ |
| id                   | INTEGER | PK autoincrement                                  |
| denominazione        | TEXT    | "UOC Affari Generali", "Centrale Operativa Territoriale (COT)"… |
| tipologia            | TEXT    | UOC / UOS / UOSD / Ufficio…                       |
| linea_organizzativa  | TEXT    | "Territorio / Distretto", "Direzione Generale"…   |
| funzioni             | TEXT    | descrizione lunga                                 |
| sede                 | TEXT    |                                                   |
| email                | TEXT    | uno o più indirizzi separati da `;` o newline     |
| parole_chiave_raw    | TEXT    | dall'Atto (raw, separate da `;`)                  |
| note_instradamento   | TEXT    | escalation/tie-breaker                            |
| priorita_base        | TEXT    | testo libero ("bassa - profilo organizzativo")     |
| motivazione_base     | TEXT    | spiegazione del match dall'Atto                    |
| analisi_strategica   | TEXT    | suggerimenti operativi                            |
| fonte                | TEXT    | "Cap. 7 - Distretto, 7.1.5 COT, p. 53-54"         |
| denominazione_norm   | TEXT    | versione normalizzata per join veloci             |
| source_file          | TEXT    | nome del MD di origine                            |
| loaded_at            | TEXT    | timestamp caricamento                             |

### `knowledge_aliases` — popolata da ALIAS_KEYWORD_SEMANTICO.md
| Campo          | Tipo    | Note                                                |
| -------------- | ------- | --------------------------------------------------- |
| id             | INTEGER | PK                                                  |
| struttura_id   | INTEGER | FK → knowledge_structures.id (NULL se non collegabile) |
| struttura_nome | TEXT    | nome originale dall'header `# STRUTTURA:`            |
| keyword        | TEXT    | keyword principale ("accesso agli atti")             |
| keyword_norm   | TEXT    | normalizzata                                         |
| sinonimi_raw   | TEXT    | separati da `;`                                      |
| contesto       | TEXT    | "Contesto operativo: …"                              |
| fonte_cap      | TEXT    | "7.1.5"                                              |
| fonte_pag      | TEXT    | "53-54"                                              |
| verificare     | INTEGER | 1 se l'alias contiene la parola "verificare"         |
| source_file    | TEXT    |                                                     |

### `documents`
| Campo | Tipo | Note |
|---|---|---|
| id | INTEGER PK | |
| filename | TEXT | nome originale upload o "pasted_text" |
| file_type | TEXT | pdf / docx / image / text / email |
| path | TEXT | percorso assoluto in `data/uploads/` (NULL per testo incollato) |
| sha256 | TEXT | hash del testo estratto (anti-duplicati) |
| oggetto | TEXT | da utente o estratto da email |
| mittente | TEXT | |
| destinatario | TEXT | |
| created_at | TEXT | default CURRENT_TIMESTAMP |
| status | TEXT | pending / processed / error |
| error_msg | TEXT | |

### `emails`
| Campo | Tipo |
|---|---|
| id | INTEGER PK |
| document_id | INTEGER FK |
| msg_id, from_addr, to_addrs, subject, date | TEXT |
| body_plain | TEXT |
| attachments_count | INTEGER |

### `extracted_texts`
| Campo | Tipo |
|---|---|
| id | INTEGER PK |
| document_id | INTEGER FK |
| text | TEXT |
| char_count | INTEGER |
| extraction_method | TEXT (pdfplumber / pypdf / tesseract_image / pasted / eml_parser…) |
| ocr_used | INTEGER (0/1) |
| extracted_at | TEXT |

### `classifications`
| Campo | Tipo | Note |
|---|---|---|
| id | INTEGER PK |
| document_id | INTEGER FK |
| ufficio_suggerito | TEXT |
| score | INTEGER (0-100) |
| priorita | TEXT (Alta / Media / Bassa) |
| criticita | TEXT (idem) |
| motivazione | TEXT |
| fonti_json | TEXT (JSON array di stringhe) |
| alternative_json | TEXT |
| co_routing_json | TEXT |
| ufficio_confermato | TEXT (NULL finché operatore non agisce) |
| confermato_at | TEXT |
| operatore_note | TEXT |
| created_at | TEXT |

### `keywords_found`
| Campo | Tipo |
|---|---|
| id | INTEGER PK |
| classification_id | INTEGER FK |
| keyword | TEXT |
| matched_text | TEXT (snippet con contesto) |
| source | TEXT (exact_keyword / exact_alias / fuzzy) |
| confidence | REAL (0.0 - 1.0) |
| struttura_id | INTEGER (per analisi successive) |

### `routing_feedback`
| Campo | Tipo |
|---|---|
| id | INTEGER PK |
| classification_id | INTEGER FK |
| suggerimento_corretto | INTEGER (0/1) |
| motivo_correzione | TEXT |
| operatore | TEXT |
| created_at | TEXT |

### `audit_log` (append-only)
| Campo | Tipo |
|---|---|
| action | TEXT (confirm / delete / reload_kb…) |
| entity | TEXT |
| entity_id | INTEGER |
| payload_json | TEXT |
| at | TEXT |

## 3. Indici

- `idx_ks_denom_norm` su `knowledge_structures(denominazione_norm)` — join veloce dagli alias.
- `idx_ka_kw_norm` su `knowledge_aliases(keyword_norm)` — lookup keyword.
- `idx_ka_struttura` su `knowledge_aliases(struttura_id)` — group by struttura.
- `idx_doc_created`, `idx_doc_sha` — filtri archivio.
- `idx_cls_doc`, `idx_cls_priorita` — filtri archivio per priorità.

## 4. Indici FTS5 (virtual tables)

| Tabella virtuale            | Content table         | Colonne indicizzate                          |
| --------------------------- | --------------------- | -------------------------------------------- |
| `documents_fts`             | `documents`           | filename, oggetto, mittente                  |
| `extracted_texts_fts`       | `extracted_texts`     | text                                         |
| `knowledge_structures_fts`  | `knowledge_structures`| denominazione, funzioni, parole_chiave_raw   |
| `knowledge_aliases_fts`     | `knowledge_aliases`   | keyword, sinonimi_raw, contesto              |

Trigger di sincronizzazione su INSERT/DELETE garantiscono allineamento.

Se la build di SQLite non include FTS5, l'app degrada a query `LIKE` (più lente
ma funzionali). La detection è in `database.has_fts5()`.

## 5. Privacy

- I file `data/octopus.db`, `data/uploads/`, `data/extracted_text/`, `logs/`
  sono **fuori dal repository** via `.gitignore`.
- Per cancellare tutto lo storico operativo: pagina **Configurazione →
  Operazioni distruttive → Elimina tutte le pratiche**.
- Il GDPR-check (`utils.scan_pii`) è informativo: segnala ma non blocca,
  in linea con il principio "favorire l'elaborazione, decide l'operatore"
  della skill di riferimento (`knowledge/skill_octopus_reference.md`).
