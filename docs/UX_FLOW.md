# UX_FLOW — Octopus Local Protocol Router

## 1. Principi adottati

| Principio                  | Applicazione concreta                                                   |
| -------------------------- | ----------------------------------------------------------------------- |
| Riduzione carico cognitivo | Una sola CTA primaria per schermata; dettagli in expander chiusi.       |
| Chiarezza operativa        | Ogni schermata risponde a "cosa devo fare ora?" con un pulsante chiaro. |
| Feedback immediato         | Badge colorati priorità, score numerico, evidenziazione keyword.        |
| Controllo umano finale     | "Conferma" e "Correggi" sempre a un click in pagina Risultato.          |
| Lean UX                    | Roadmap a versioni piccole (0.1 → 1.0), feedback loop in `routing_feedback`. |
| Prototipazione rapida      | Streamlit consente refresh <1s per validare layout senza ricompilare.   |

## 2. Schermate (flow)

```
┌─────────┐    ┌────────────────┐    ┌────────────┐    ┌──────────┐
│  Home   │ ── │ Nuova pratica  │ ── │ Risultato  │ ── │ Archivio │
└─────────┘    └────────────────┘    └────────────┘    └──────────┘
     │                                      │                │
     │                                      ▼                ▼
     │                              ┌──────────────┐  ┌──────────────┐
     └─────────────────────────────▶│ Validazione  │  │  Config      │
                                    │     UX       │  │              │
                                    └──────────────┘  └──────────────┘
```

### Home

- 3 metriche in alto: totale pratiche, confermate, oggi.
- Lista ultime 10 pratiche con ufficio + badge priorità.
- CTA: **Nuova pratica** (l'unica primary in pagina).

### Nuova pratica

3 tab — *File*, *Email/EML*, *Testo incollato* — per coprire le 3 strade di ingresso.
Solo i campi essenziali (oggetto, mittente facoltativi). CTA: **Analizza**.

### Risultato

Schermata densa MA organizzata in card + expander:

1. **Sintesi documento** (1 riga, 4 colonne).
2. **Card ufficio suggerito** (visibile a colpo d'occhio): nome + badge score + badge priorità + email.
3. **Motivazione** (testo libero, 1 paragrafo).
4. Expander chiusi di default: priorità/dettaglio, keyword, anteprima testo, fonti, co-routing, alternative.
5. **3 pulsanti azione**: ✅ Conferma, ✏️ Correggi (popover con selectbox), 📥 Esporta.

> Il principio è "**informazione progressiva**": chi vuole agire vede tutto
> in 1 schermata senza scroll, chi vuole approfondire apre gli expander.

### Archivio

Filtri compatti in alto (testo, priorità, data da/a), risultati in container con bordo.
Esportazione CSV/Excel/JSON in fondo.

### Configurazione

Stato sistema (OCR, fuzzy threshold), stato knowledge, ricarica MD, sezione
"operazioni distruttive" in expander dedicato.

### Validazione UX

Metrica accuratezza apparente (% suggerimenti corretti) + ultimi feedback.
Serve a chiudere il loop Lean UX: misuro → apprendo → miglioro alias o soglie.

## 3. Wireframe testuale — Risultato

```
+---------------------------------------------------------------+
| Risultato analisi                            ●●●              |
+---------------------------------------------------------------+
| File: 2026-06-08_diffida.pdf  Oggetto: ...  Mittente: ...      |
+---------------------------------------------------------------+
| ╭─ Ufficio suggerito ──────────────────────────────────────╮  |
| │ UOC Affari Generali     UOC                              │  |
| │ [Score 87 Alto]  [🟡 Media]                              │  |
| │ 📧 affarigenerali@aulss9.veneto.it                       │  |
| ╰──────────────────────────────────────────────────────────╯  |
| Motivazione: Il testo contiene riferimenti a protocollo...    |
+---------------------------------------------------------------+
| ▸ 🚦 Priorità e criticità - dettaglio                         |
| ▸ 🔑 Keyword trovate (5)                                       |
| ▸ 📜 Anteprima testo (con evidenziazioni)                     |
| ▸ 📚 Fonti Atto Aziendale                                     |
| ▸ 🔁 Alternative escluse (3)                                  |
+---------------------------------------------------------------+
| [✅ Conferma e salva]  [✏️ Correggi]  [📥 Esporta CSV]        |
+---------------------------------------------------------------+
```

## 4. Strategia Lean UX

1. **Build**: MVP 0.1 = pipeline + 6 schermate (questa release).
2. **Measure**: ogni conferma/correzione finisce in `routing_feedback`. La pagina
   *Validazione UX* mostra la % di suggerimenti corretti.
3. **Learn**: se l'accuratezza scende sotto una soglia (es. 80%) si analizzano
   le correzioni per:
    - aggiungere alias mancanti in `ALIAS_KEYWORD_SEMANTICO.md`;
    - aggiustare pesi in `scoring_rules.json`;
    - aggiungere parole-spia in `criticita.json`.
3. **Iterate**: niente riavvio dell'app per le modifiche ai JSON; per i MD
   basta un click su "Ricarica knowledge".

## 5. Raccolta feedback

Il pannello *Validazione UX* è il punto centrale: ogni operatore può vedere
storico e accuratezza, e il team UX può estrarre le top correzioni per
prioritizzare modifiche alla knowledge base.
