# 🐙 Octopus Local Protocol Router · v0.3

**Smistamento protocollo ULSS 9 — locale, offline, supporto decisionale.**

> 🆕 **v0.3.1 (giugno 2026)** — revisione completa con knowledge reale **inclusa
> nella repo** (Atto Aziendale V3.4: 50 strutture univoche, 771 keyword),
> installazione **con un doppio click** (`INSTALLA_OCTOPUS.bat`),
> 6 bug critici corretti. Elaborazione 100% locale, nessun controllo bloccante.
> Stress test 21/21 + 16/16 ✅ · pytest 34/34 ✅ · ~300 ms/classificazione.
> Dettagli in [`CHANGELOG.md`](CHANGELOG.md).

Octopus aiuta operatori di protocollo, segreterie amministrative e uffici di
smistamento a individuare rapidamente l'ufficio competente per documenti,
PEC, email, scansioni e allegati, basandosi sull'**Atto Aziendale** e su una
**knowledge base di alias semantici**. Tutto in locale, sul PC dell'operatore.

> **Non sostituisce l'operatore.** Produce una proposta motivata, correggibile
> e verificabile. La conferma è sempre umana.

---

## Caratteristiche principali

- ✅ **100% offline.** Nessuna API cloud, nessuna telemetria, nessun LLM remoto.
- ✅ **Funziona su PC Windows standard** anche non performanti.
- ✅ Acquisizione PDF (testuali e scansionati), DOCX, immagini, email `.eml`, testo incollato.
- ✅ OCR opzionale (Tesseract). Se non installato, app degrada in modalità "solo testo".
- ✅ Matching keyword + alias + fuzzy con motivazione esplicita.
- ✅ Scoring uffici 0–100 + co-routing + alternative.
- ✅ Priorità 🔴 Alta / 🟡 Media / 🟢 Bassa basata su parole-spia oggettive (no tono emotivo).
- ✅ Storico in SQLite con ricerca full-text (FTS5).
- ✅ Export CSV / Excel / JSON.
- ✅ Conferma o correzione manuale sempre a un click.

---

## Prerequisiti

- **Python 3.12+** (testato anche su 3.13).
- (Opzionale) **Tesseract OCR** per scansioni. Su Windows:
  https://github.com/UB-Mannheim/tesseract/wiki
- (Opzionale, per OCR di PDF) **poppler** (per `pdf2image`) **oppure**
  `PyMuPDF` (alternativa Python-only).

---

## Installazione — UN DOPPIO CLICK (consigliata)

> Nessun prompt dei comandi: tutto avviene con doppio click.

1. **Scarica la repo**: pulsante verde **`<> Code` → `Download ZIP`** su GitHub,
   poi scompatta lo ZIP dove preferisci (es. `C:\Octopus`).
2. **Doppio click su `INSTALLA_OCTOPUS.bat`** — lo script in automatico:
   - verifica Python (se manca, ti indica dove scaricarlo),
   - crea l'ambiente isolato `.venv`,
   - installa le dipendenze,
   - carica la knowledge ULSS 9 V3.4 (50 strutture, 771 keyword),
   - crea l'icona **Octopus** sul Desktop.
3. **Doppio click sull'icona Octopus** (o su `AVVIA_OCTOPUS.bat`): il browser
   si apre da solo su `http://localhost:8501`.

Unico prerequisito: **Python 3.10+** installato con l'opzione
*"Add python.exe to PATH"* (https://www.python.org/downloads/).

### (Opzionale) Eseguibile `.exe`

Doppio click su **`CREA_EXE.bat`**: genera `dist\OctopusRouter\OctopusRouter.exe`
con PyInstaller (5–10 minuti, una sola volta). Da quel momento
`AVVIA_OCTOPUS.bat` usa l'eseguibile. Per un setup distribuibile ad altri PC,
apri `installer.iss` con [Inno Setup](https://jrsoftware.org/isinfo.php) e premi
*Build*: ottieni `installer_output\OctopusRouter_Setup.exe`.
> Nota: l'exe va compilato **su Windows** (PyInstaller non cross-compila).

### Installazione manuale (alternativa per sviluppatori)

```powershell
cd octopus-local-protocol-router
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -c "from knowledge_loader import load_knowledge_into_db; load_knowledge_into_db(reset=True)"
python launcher.py
```

### Tesseract (opzionale)

- Installa il binario da: https://github.com/UB-Mannheim/tesseract/wiki
- Se non lo aggiungi al `PATH`, indica il percorso in `config/app_settings.json`:

```json
"ocr": {
  "enabled": true,
  "tesseract_cmd": "C:\\Program Files\\Tesseract-OCR\\tesseract.exe",
  "lang": "ita+eng",
  "min_text_chars_for_no_ocr": 200
}
```

---

## Avvio

Doppio click sull'icona **Octopus** sul Desktop, oppure su `AVVIA_OCTOPUS.bat`.
In alternativa da terminale: `streamlit run app.py` o `python launcher.py`.

Si apre nel browser su `http://localhost:8501`. Tutto resta sul PC.

---

## Struttura progetto

```
octopus-local-router/
├── app.py                # Dashboard Streamlit (6 schermate)
├── ocr.py                # OCR opzionale (degrada se Tesseract manca)
├── document_parser.py    # PDF/DOCX/immagini/txt
├── email_parser.py       # .eml + testo incollato
├── knowledge_loader.py   # Parser MD Atto + Alias
├── keyword_engine.py     # Estrazione keyword esatte/alias/fuzzy
├── classifier.py         # Scoring 0–100 + co-routing
├── priority_engine.py    # Priorità/criticità
├── database.py           # SQLite + FTS5
├── export.py             # CSV / Excel / JSON
├── ux_helpers.py         # Badge, evidenziazione, card
├── utils.py              # Logging, paths, normalizzazione IT
├── config/
│   ├── app_settings.json
│   ├── criticita.json
│   └── scoring_rules.json
├── knowledge/            # File MD knowledge (vedi sotto)
├── data/                 # uploads/, extracted_text/, exports/, octopus.db
├── logs/                 # log rotanti locali
├── tests/                # pytest
└── docs/                 # ARCHITECTURE, UX_FLOW, DATA_MODEL, ROADMAP...
```

---

## Knowledge base

I file in `knowledge/` definiscono cosa il sistema sa. La repo contiene
**solo file demo fittizi** che mostrano il formato atteso. Per usare il
sistema con dati reali della tua organizzazione, sostituiscili con i tuoi.

### File demo versionati nel repo

| File                                  | Cosa contiene                                                      |
| ------------------------------------- | ------------------------------------------------------------------ |
| `AttoAziendale_demo.md`               | 5 strutture esempio (Affari Generali, RU, COT, Servizi Tecnici, Trasparenza) — solo per mostrare il formato |
| `ALIAS_KEYWORD_demo.md`               | ~17 keyword+sinonimi di esempio mappati alle 5 strutture demo      |
| `Le Metodologie Vincenti nell UX Design.txt` | Riferimento UX (non entra nel motore di matching)             |

### Usare i tuoi file reali (modalita' locale)

Hai due opzioni:

**Opzione A - sostituisci direttamente i demo** (semplice):

1. Apri `AttoAziendale_demo.md` e sostituiscine il contenuto con il tuo Atto
   Aziendale (stesso formato: tabella markdown a 12 colonne).
2. Apri `ALIAS_KEYWORD_demo.md` e sostituiscine il contenuto con la tua mappa
   keyword (stesso formato: sezioni `# STRUTTURA:` + blocchi `## Keyword:`).
3. Esegui `python knowledge_loader.py` per ricaricare il DB.

**Opzione B - aggiungi i tuoi file in parallelo con override locale** (per
mantenere puliti i demo della repo):

1. Metti i tuoi file in `knowledge/`, con nomi diversi dai demo
   (es. `AttoAziendale_<organizzazione>.md`).
2. Crea `config/app_settings.local.json` con questo contenuto, sostituendo i
   nomi dei file:

   ```json
   {
     "paths": {
       "atto_aziendale_file": "knowledge/AttoAziendale_<organizzazione>.md",
       "alias_keyword_file":  "knowledge/ALIAS_KEYWORD_<organizzazione>.md"
     }
   }
   ```

3. Esegui `python knowledge_loader.py` per ricaricare il DB.

Il file `config/app_settings.local.json` e' escluso da git (`.gitignore`), cosi'
le tue impostazioni personali restano sul tuo PC e non vengono pubblicate.

> **Privacy**: il `.gitignore` esclude per default `data/`, `logs/`,
> `config/app_settings.local.json` e tutti i file `knowledge/AttoAziendale_*.md`
> diversi dal demo. Verifica con `git status` prima di pushare.

Per ricaricare la knowledge dopo una modifica ai file MD:

```powershell
python knowledge_loader.py
```

oppure dalla schermata **Configurazione → Ricarica knowledge**.

---

## Uso quotidiano (5 secondi per pratica)

1. **Nuova pratica** → tab File / Email / Testo.
2. Octopus mostra: ufficio suggerito, score, priorità, motivazione, keyword, fonti.
3. **✅ Conferma** oppure **✏️ Correggi** (selectbox con tutti gli uffici dell'Atto).
4. Pratica salvata in SQLite, esportabile dall'**Archivio**.

---

## Esportazione

Dalla schermata **Archivio** o **Risultato**: CSV (default), Excel (richiede
`pandas`+`openpyxl`), JSON. Gli export finiscono in `data/exports/` con
timestamp nel nome.

Campi esportati: `id_pratica, data, filename, oggetto, mittente,
ufficio_suggerito, ufficio_confermato, score, priorita, criticita, keyword,
fonti, note_operatore`.

---

## Test

```powershell
python -m pytest tests -v
```

Coverage attesa: 24 test pytest passanti.

### Stress test reali (v0.2)

Suite di 21 casi che riproducono pratiche tipiche di Ufficio Protocollo
(noleggio, vending, vaccinazioni, infortuni SPISAL, accesso atti, diffida,
edge case…):

```powershell
python -X utf8 tests/stress_test_classifier.py
```

Output atteso: `Risultato: 21/21 OK (100.0%)`.

### Generazione knowledge dall'Excel ufficiale

Se hai i file `AttoAziendale_ULSS9_database_grezzo.V3.4.xlsx` e
`ALIAS_KEYWORD.xlsx`, il convertitore produce i due markdown attesi dal
parser e li scrive in `knowledge/` (ignorati da git):

```powershell
python -X utf8 tools/build_knowledge_md.py `
  --atto  "D:\path\AttoAziendale_ULSS9_database_grezzo.V3.4.xlsx" `
  --alias "D:\path\ALIAS_KEYWORD.xlsx"
python knowledge_loader.py
```

---

## Build standalone Windows (opzionale)

```powershell
pip install pyinstaller
pyinstaller pyinstaller.spec --noconfirm
```

L'output va in `dist/OctopusRouter/`. Per problemi di percorso con Streamlit
vedi `docs/GITHUB_SETUP.md`.

---

## Pubblicazione GitHub

Vedi `docs/GITHUB_SETUP.md` — riassunto:

```powershell
git init
git add .
git commit -m "Octopus Local Protocol Router - MVP 0.1"
git branch -M main
git remote add origin https://github.com/<utente>/octopus-local-router.git
git push -u origin main
```

⚠️ Prima di pubblicare verifica `.gitignore` — i file knowledge contengono
dati istituzionali (non necessariamente personali ma comunque sensibili).

---

## Limiti noti

- Il classificatore degrada quando il testo è molto breve (< 5 parole).
- Il fuzzy matching è attivo solo su multi-word per evitare falsi positivi.
- L'OCR su PDF richiede `poppler` o `PyMuPDF` come fallback.
- La priorità è basata su parole-spia: testi senza segnali oggettivi finiscono
  in "Bassa" anche se urgenti (è una scelta — vedi `priority_engine.py`).

---

## Roadmap

Vedi [`docs/ROADMAP.md`](docs/ROADMAP.md). In sintesi:

- **0.1** (MVP, attuale) — pipeline completa, salvataggio, export.
- **0.2** — feedback più ricco, statistiche errori, filtri archivio avanzati.
- **0.3** — config da UI, export Excel formattato, dashboard analitica.
- **1.0** — installer Windows MSI, profili utente, backup locale.

---

## Licenza

[MIT](LICENSE)
