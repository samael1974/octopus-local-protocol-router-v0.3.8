# Audit motore Octopus v0.3.5 — criticità individuate (12/06/2026)

Analisi **read-only**: nessuna modifica applicata al motore. Ogni criticità ha
evidenza misurata in sandbox (copia identica del repo) e una proposta di fix
**da approvare** prima dell'implementazione.

Legenda gravità: 🔴 alta (impatto concreto su precisione o tempi) ·
🟡 media (rischio reale, impatto episodico) · 🟢 bassa (igiene/robustezza).

---

## A. EFFICIENZA

### 🔴 C1 — Cache regex sottodimensionata: ~4.700 ricompilazioni a ogni classificazione
- **Evidenza:** needle totali (keyword+sinonimi) = **5.626**; `_kw_pattern` ha
  `lru_cache(maxsize=4096)`. Misura: dopo 1 classify → 4.948 miss; alla seconda
  → altri ~4.700 miss (thrashing permanente, la cache non va mai a regime).
- **Impatto:** il matching lessicale costa **158 ms su 165 ms totali (96%)**.
- **Fix proposto (1 riga, rischio nullo):** `maxsize=None` oppure pattern
  precompilati dentro `_load_alias_index` (già cached per stamp KB).
  Stima: classificazione da ~165 ms a ~10-30 ms.

### 🟡 C2 — Scansione lineare di 5.626 needle senza prescreening
- Ogni classify esegue una `re.search` per quasi ogni needle. Un prescreen sui
  token del testo (o un automa Aho-Corasick) ridurrebbe di 10-50×. Da valutare
  **solo dopo C1** (potrebbe bastare).

### 🟢 C3 — 14 letture JSON da disco per ogni classificazione
- **Evidenza:** `app_settings.json` ×5, `app_settings.local.json` ×5,
  `scoring_rules.json` ×2, `criticita.json`, `cooccurrence_rules.json`.
- Costo piccolo su disco locale ma lavoro inutile ripetuto. Fix: cache con
  invalidazione su mtime in `utils.load_json`.

### 🟢 C4 — 32 alias duplicati in KB (sezioni STRUTTURA doppie nel file MD)
- SIAN, SISP, SPISAL hanno sezioni duplicate con keyword identiche. Il dedup
  degli hit ne annulla l'effetto sul punteggio, ma raddoppia le scansioni e
  sporca i conteggi. Fix: pulizia del file MD (solo knowledge, zero codice).

---

## B. EFFICACIA (scoring)

### 🔴 C5 — +20 punti fissi non discriminanti a ogni candidato
- **Evidenza:** `email_recapito_presente` (+10) e `fonte_atto_presente` (+10)
  dipendono dalla *struttura*, non dal testo: presenti nel breakdown del
  vincitore **29/29 volte**. Tutti i candidati partono di fatto da +20.
- **Impatto:** comprime la scala reale a ~80 punti, gonfia la confidenza
  percepita (soglie 50/75 calibrate su una scala finta), rende i breakdown
  fuorvianti per l'operatore ("perché 55?" — 20 sono boilerplate).
- **Fix proposto:** rimuovere i due pesi (o ridurli a 0 in scoring_rules) e
  ricalibrare le soglie con l'eval set. Richiede ri-validazione completa.

### 🟡 C6 — Normalizzazione semantica min-max "promuove" sempre il top relativo
- `semantic_rank` normalizza min-max *per query*: il migliore relativo prende
  sempre norm≈1 → fino a +35 anche con punteggio BM25 raw mediocre (basta
  superare la soglia 3.2). Presente nel vincitore 29/29. Rischio: testi fuori
  dominio ricevono comunque un candidato "convinto".
- **Fix proposto:** normalizzazione assoluta (es. saturazione su raw) o tetto
  del contributo semantico quando il raw è basso.

### 🟡 C7 — `linea_organizzativa_match` (+15) usa substring, non word-boundary
- `any(tok in text_norm ...)`: un token generico della linea organizzativa
  ("territoriale", "ospedaliera", "amministrativa") presente *come sottostringa*
  nel testo dà +15. Osservato assegnare +15 a strutture sbagliate (N5, N13).
- **Fix proposto:** word-boundary + escludere token generici (stopword di dominio).

### 🟡 C8 — Fuzzy `partial_ratio`: falsi positivi con confidence quasi-esatta
- **Evidenza:** 'autorizzazione ADI' matcha "AUTORIZZAZIONE ALLA…" (conf 0.94)
  su un atto smart working; 'formazione sicurezza' su un atto cloud. 4 FP su 29
  atti dell'eval set. Confidence fuzzy 0.85-0.95 ≈ alias esatto (0.95); la
  penalità (-5) scatta solo se i fuzzy superano gli esatti.
- **Fix proposto:** confidence fuzzy ridotta (es. ×0.7) e/o `token_set_ratio`
  al posto di `partial_ratio`, soglia 90+. Misurare su eval set.

### 🟡 C9 — Nessun peso per rarità della keyword (handoff §8.2 non implementato)
- Nel lessicale "manutenzione" vale quanto "antincendio". Già causa storica di
  errori (R5). Le regole di co-occorrenza tamponano i casi noti, non la classe.
- **Fix proposto:** fattore IDF-like dal corpus BM25 (già calcolato) applicato
  a `keyword_alias_similarity`.

### 🟢 C10 — `atto_funzioni_match` (peso 25) quasi morto
- Scatta 1/29. Peso alto su un segnale che non si verifica quasi mai: o si
  rivede il criterio (oggi: keyword canonica ⊆ testo funzioni) o si elimina.

### 🟢 C11 — `multi_keyword_bonus` conta keyword canoniche distinte
- Gruppi alias ridondanti (cfr. C4) possono gonfiarlo. Verificare dopo pulizia KB.

---

## C. PRIORITÀ

### 🟡 C12 — Le scadenze espresse come DATA non producono segnale
- **Evidenza:** "riscontro **entro il 14/06/2026**" (2 giorni) → priorità
  **Bassa**. Solo il pattern "entro N giorni" è gestito; una data esplicita
  produce la nota "presenza di data esplicita" ma nessun livello.
- **Fix proposto:** parse della data (dd/mm/yyyy) e confronto con oggi usando
  le stesse finestre alta/media. Impatto operativo potenzialmente alto per PEC
  con diffide/termini.

### 🟢 C13 — Incoerenza finestre scadenza: codice 7 giorni, config 3
- Default nel codice `deadline_days_high=7`, `scoring_rules.json` dice 3 (vince
  il config: "entro 5 giorni" → Media). Decidere la finestra giusta col
  responsabile e allineare il default.

---

## D. ROBUSTEZZA / UX

### 🟢 C14 — Output non deterministico nel motivo del co-routing
- `', '.join({set})`: l'ordine delle keyword cambia tra esecuzioni a parità di
  input. Sgradevole in audit/archivio. Fix: `sorted(...)`.

### 🟢 C15 — Gli estratti mostrano il testo normalizzato, non l'originale
- `matched_text` è minuscolo e senza punteggiatura: per l'operatore è meno
  leggibile e non corrisponde al documento. Fix: excerpt sull'originale.

---

## Priorità di intervento suggerita (quando approvato)

| Fase | Criticità | Rischio fix | Beneficio |
|------|-----------|-------------|-----------|
| 1 | C1 (+C14) | nullo | classificazione ~5-10× più veloce |
| 2 | C12 + C13 | basso | priorità corrette su scadenze a data |
| 3 | C7, C8 | basso-medio | meno falsi positivi (validare con eval set) |
| 4 | C5, C6 | medio | scala punteggi onesta; richiede ricalibrazione soglie |
| 5 | C9 | medio | precisione di classe (era §8.2 handoff) |
| — | C3, C4, C10, C11, C15 | basso | igiene, quando capita |

**Metodo:** ogni fase va misurata con `python3 eval/run_eval.py` (29/29 oggi) +
pytest 42 + stress 21+16 prima e dopo. Una fase per volta, mai insieme.

## Cosa NON è emerso
- Nessun bug di correttezza nel flusso principale (eval 29/29).
- Il fuzzy costa solo ~4.6 ms (3%): non è lui il collo di bottiglia.
- BM25 e priority engine: veloci (0.4 ms ciascuno) e stabili.
- GDPR/PII: non analizzato in questo audit (fuori perimetro motore di routing).
