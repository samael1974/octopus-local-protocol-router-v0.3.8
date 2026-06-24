# ROADMAP — Octopus Local Protocol Router

## MVP 0.1 (attuale)

Obiettivo: una persona del Protocollo apre un documento o incolla un'email,
in 5 secondi ottiene una proposta motivata di smistamento e può confermare
o correggere.

- [x] Acquisizione PDF, DOCX, immagini, txt, email `.eml`, testo incollato.
- [x] OCR opzionale (Tesseract) con degrado pulito se assente.
- [x] Parsing dei file MD knowledge (Atto Aziendale + alias).
- [x] Caricamento in SQLite con FTS5 (degrado se FTS5 manca).
- [x] Estrazione keyword esatte + alias + fuzzy (rapidfuzz).
- [x] Classificatore con scoring 0-100, co-routing, alternative, motivazione.
- [x] Calcolo priorità basato su parole-spia oggettive (no tono emotivo).
- [x] Dashboard Streamlit con 6 schermate.
- [x] Conferma o correzione manuale + feedback loop.
- [x] Export CSV / JSON (+ Excel se pandas presente).
- [x] Test pytest (24 test).

## 0.2

Obiettivo: ridurre frizione operativa e aumentare la qualità della knowledge.

- [ ] Parsing PEC `.eml` con riconoscimento allegati e separazione corpo/firma.
- [ ] Archivio: filtri avanzati per ufficio confermato, source, OCR usato.
- [ ] Pagina "feedback loop avanzato": top correzioni, alias mancanti suggeriti.
- [ ] Pulsante "duplica analisi" per testare correzioni a una pratica senza
      ri-caricare il file.
- [ ] Highlight keyword anche nel testo OCR completo (non solo anteprima).
- [ ] Salvataggio incrementale del testo OCR su file per audit indipendente dal DB.

## 0.3

Obiettivo: configurazione e analitica dalla UI, niente più toccare i JSON a mano.

- [ ] Editor `criticita.json` e `scoring_rules.json` dalla pagina Configurazione.
- [ ] Export Excel formattato (colori per priorità, larghezze colonna).
- [ ] Dashboard statistiche: pratiche/giorno, ufficio più frequente,
      priorità più frequente, % accuratezza.
- [ ] Statistiche errori OCR (pagine senza testo → suggerisci ricalcolo).
- [ ] Importazione batch (cartella) con report aggregato.

## 1.0

Obiettivo: deployment "no-friction" per più operatori, audit conforme.

- [ ] Installer Windows `.msi` (PyInstaller + wix toolset).
- [ ] Profili utente locali (più operatori sullo stesso PC).
- [ ] Backup automatico del DB su cartella scelta (no cloud).
- [ ] Audit log completo esportabile per ispezione.
- [ ] Motore regole avanzato: condizioni booleane configurabili
      (es. "se contiene X **e** mittente è Y → ufficio Z").
- [ ] Documentazione amministrativa: scheda privacy, policy retention,
      registro trattamenti (template).

## Idee per >1.0 (backlog)

- [ ] Multi-utente con DB SQLite condiviso in cartella di rete (Windows share).
- [ ] Plugin "modelli locali" (es. spaCy ITA) per migliorare il fuzzy matching.
- [ ] Schedulazione import cartella (watch folder).
- [ ] Esportazione verso applicativi di protocollo esistenti (CSV con tracciato dedicato).
