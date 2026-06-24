# ARCHITECTURE — Octopus Local Protocol Router

## 1. Strati

L'applicazione è organizzata in 4 strati ortogonali + cross-cutting:

| Strato            | Responsabilità                                                  | Moduli                                          |
| ----------------- | --------------------------------------------------------------- | ----------------------------------------------- |
| **Ingest**        | Riconosce tipo file, estrae testo, OCR opzionale, parsa email   | `document_parser`, `email_parser`, `ocr`        |
| **Knowledge**     | Carica i 3 MD in SQLite+FTS5, normalizza, espone query          | `knowledge_loader`, `database`                  |
| **Decision**      | Trova keyword, applica alias, calcola score uffici e priorità   | `keyword_engine`, `classifier`, `priority_engine` |
| **UI + Persist.** | Streamlit (6 schermate), audit, export                          | `app`, `ux_helpers`, `export`, `database`       |
| Cross-cutting     | Logging, paths, normalizzazione IT, scan PII                    | `utils`, `config/*.json`                        |

Niente strato di rete: l'app è offline by-design.

## 2. Diagramma componenti

```mermaid
flowchart TB
    subgraph UI["Streamlit UI (app.py)"]
        H[Home] --> NP[Nuova pratica]
        NP --> R[Risultato]
        R --> A[Archivio]
        A --> CFG[Config]
        CFG --> VAL[Validazione UX]
    end

    subgraph INGEST["Ingest"]
        DP[document_parser]
        EP[email_parser]
        OCR[ocr]
    end

    subgraph DECISION["Match & Decision"]
        KE[keyword_engine]
        CL[classifier]
        PE[priority_engine]
    end

    subgraph KB["Knowledge Base"]
        KL[knowledge_loader]
        CFGJ[(config/*.json)]
    end

    subgraph PERSIST["Persistence"]
        DB[(SQLite + FTS5)]
        EX[export]
    end

    NP --> DP & EP
    DP --> OCR
    DP -->|testo| KE
    EP -->|testo| KE
    KE --> CL
    CL --> PE
    PE --> R
    KL --> DB
    KE -. legge .-> DB
    CL -. legge .-> DB
    CL -. legge .-> CFGJ
    PE -. legge .-> CFGJ
    R --> DB
    A -. legge .-> DB
    A --> EX
```

## 3. Diagramma flusso dati

```mermaid
flowchart LR
    IN[File / Testo / EML] --> TYP{Tipo?}
    TYP -->|PDF testuale| TXT1[pdfplumber/pypdf]
    TYP -->|PDF scansionato| OCR1[Tesseract via pdf2image/PyMuPDF]
    TYP -->|Immagine| OCR2[pytesseract]
    TYP -->|DOCX| DOC[python-docx]
    TYP -->|EML / testo email| EML[email_parser]
    OCR1 --> NORM
    OCR2 --> NORM
    TXT1 --> NORM
    DOC --> NORM
    EML --> NORM
    NORM[Normalizzazione IT] --> KW[Estrazione keyword<br/>esatte + alias + fuzzy]
    KW --> SCORE[Scoring uffici 0-100<br/>+ co-routing]
    KW --> CRIT[Match criticita.json]
    SCORE --> PRIO[Priorità]
    CRIT --> PRIO
    SCORE --> OUT[Proposta motivata]
    PRIO --> OUT
    OUT --> OP{Operatore<br/>conferma?}
    OP -->|✅| SAVE[(SQLite)]
    OP -->|✏️ correggi| SAVE
    SAVE --> EXPO[Export CSV/Excel/JSON]
```

## 4. Decisioni architetturali

- **Niente ORM.** SQLite è semplice, le query sono brevi, l'ORM aggiungerebbe complessità.
- **FTS5 opzionale.** Se la build di SQLite non lo include, l'app degrada a `LIKE`.
- **Knowledge in DB, non in memoria.** Permette di ricaricare i file MD senza
  riavviare l'app e di sfruttare FTS5 per la ricerca.
- **Streamlit.** Permette prototipazione UX rapida (refresh sub-secondo),
  niente build chain JS, ed è installabile su Windows senza configurazione web server.
- **Lazy import per librerie pesanti** (pytesseract, pdf2image, PyMuPDF):
  l'app si avvia anche se mancano.
- **Configurazione separata dal codice** (`config/*.json`): le soglie di
  matching e le parole-spia di criticità si modificano senza ricompilare.

## 5. Estensibilità

Per aggiungere una nuova **fonte di documento** (es. PEC scaricata da IMAP):

1. Crea un parser dedicato (es. `imap_parser.py`) che ritorni un dict
   compatibile con `_persist_and_classify` in `app.py`.
2. Aggiungi un nuovo tab in `page_nuova_pratica()`.
3. (Opzionale) Aggiungi una tabella `imap_messages` se servono metadati specifici.

Per aggiungere una nuova **regola di scoring**:

1. Aggiungi il peso in `config/scoring_rules.json`.
2. Calcola il contributo in `classifier._score_struttura()`.
3. Aggiorna `breakdown` per esporlo all'utente.
