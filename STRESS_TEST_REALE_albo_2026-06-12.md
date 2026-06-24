# Stress test reale — Albo ULSS 9 (atti protocollati, 12/06/2026)

Fonte: https://alboonline-aulss9.cegekaservices.com/ (219 atti, periodo 05–11/06/2026).
Oggetti verbatim. 16 atti **nuovi** (nessuno riusato dalla batteria dell'11/06).
Predizioni sandbox = stesso codice/KB dell'installato (v0.3.4, KB 791 alias).

## Risultati prima/dopo le patch v0.3.4

| # | Atto | Oggetto (sintesi) | v0.3.3 (prima) | v0.3.4 (dopo) | Atteso | Esito |
|---|------|-------------------|----------------|----------------|--------|-------|
| N1 | Det.1127 | Cessazione incarico medico curante, elenco aziendale | Cure Primarie | Cure Primarie 55 | Cure Primarie | ✅ |
| N2 | Det.1125 | PNRR CdC Montecchia — perizia di variante lavori ristrutturazione | ❌ Attività Specialistica 85 | **Servizi Tecnici 83** | Tecnico | ✅ fix |
| N3 | Det.1124 | Farmacia all'Angelo — autorizzazione direttore responsabile | Farmaceutica | Farmaceutica 70 | Farmaceutica | ✅ |
| N4 | Det.1122 | Approvazione cassa economale ex ULSS 22 | Provveditorato/Econ. | Provveditorato 55 | Provv./Economato | ✅ |
| N5 | Det.1119 | Accettazione donazione associazione → Chirurgia Senologica | ❌ URP / Integr. Percorsi | **Affari Generali 66** | Affari Generali | ✅ fix |
| N6 | Det.1113 | Permessi retribuiti L.104/92 | HR 66 | HR 66 | HR | ✅ |
| N7 | Det.1112 | Risoluzione rapporto lavoro — APE sociale | HR 83 | HR 83 | HR | ✅ |
| N8 | Del.713 | Autorizzazione smart working dipendente | HR 66 | HR 66 | HR | ✅ |
| N9 | Del.706 | Mobilità volontaria dirigente medico gastroenterologia | HR 81 | HR 81 | HR | ✅ |
| N10 | Del.726 | Fornitura farmaco AXITINIB, affidamento diretto, a contrarre | Farmaceutica 65 | Farmaceutica 65 | *policy aperta* | ☑️ coerente |
| N11 | Del.711 | Gara regionale fornitura annuale farmaci, a contrarre | Farmaceutica 61 | Farmaceutica 61 | *policy aperta* | ☑️ coerente |
| N12 | Del.707 | PNRR M1C1 cloud — Polo Strategico Nazionale | ❌ Attività Specialistica 70 | **Sistemi Informativi 66** | Sistemi Inf. | ✅ fix |
| N13 | Del.703 | MEPA servizi assistenza/manutenzione/sviluppo sw rendicontazione MMG | Provveditorato 81 | Provveditorato 81 (co: Cure Primarie) | Sistemi Inf. | ⚠️ lacuna R1 |
| N14 | Del.712 | Alienazione immobile Soave — trattativa privata | Tecnico 55 | Tecnico 55 | Tecnico/Patrimonio | ✅ |
| N15 | Del.709 | Screening colon-retto — rinnovo accordo IRCCS Negrar | Screening 91 | Screening 91 | Epidemiologia/Screening | ✅ |
| N16 | Del.718 | Assunzione 3 dirigenti veterinari da graduatoria | HR 56 | HR 56 | HR (ambiguo vet.) | ✅ |

**Bilancio: 15/16 corretti (94%)** — era 12/16 (75%) con la KB v0.3.3.
N13 resta la lacuna storica R1 (software senza la parola "software": serve co-occorrenza).

## Causa radice scoperta (sistemica, non da overfit)

1. **Alias "CUP" (Centro Unico Prenotazioni) matchava i codici CUP di progetto**
   (`CUP: F68I22000180001`), presenti in *tutti* gli atti PNRR → falso positivo
   ricorrente verso UOS Attività Specialistica (N2, N12 e potenzialmente decine
   di atti/settimana). Fix: scrub `CIG/CUP + codice` in `utils.normalize_text`.
   Il "CUP" standalone (prenotazioni) continua a matchare.
2. **Titoli-programma PNRR come boilerplate**: "CASE DELLA COMUNITÀ E PRESA IN
   CARICO DELLA PERSONA" compare nell'oggetto di ogni atto dell'investimento 1.1
   a prescindere dalla competenza (lavori, arredi, attivazione servizi) e
   generava 3 hit territoriali fissi. È "tipo di programma", non "competenza"
   (HANDOFF §8.1). Fix: scrub dei titoli-programma; i riferimenti specifici
   ("casa della comunità di Nogara") continuano a instradare.

## Verifica della classe PNRR dopo le patch (comportamento differenziato corretto)

- Perizia variante / SAL lavori → **Servizi Tecnici** (75–83) ✅
- Completamento + attivazione servizi CdC → **Cure Primarie** (61) ✅
- Fornitura arredi ospedali di comunità → **Provveditorato** (66) ✅
- Opere da cartongessista → **Servizi Tecnici** (81) ✅

## Conferma fix storici v0.3.3 (invariati)

- Antincendio Magalini → Tecnico 66 + SPP co-routing ✅
- Citazione in appello → Ufficio Legale 83 🔴 Alta ✅
- WINWASTE (R1) → Provveditorato, co-routing SI ancora assente ⚠️ (invariato)

## Non-regressione

`pytest` **42/42** · `stress_test_classifier` **21/21** · `stress_test_v03` **16/16**.
Benchmark: ~191 ms/classificazione. KB: 786 → **791 alias**.

## Lacune residue

1. **N13/R1** — software/servizi IT acquistati via MEPA senza la parola
   "software" nell'oggetto: serve regola di co-occorrenza o backend embeddings.
2. **Policy farmaci** (N10/N11): oggi vince Farmaceutica; decidere se il
   "a contrarre" farmaci debba andare a Provveditorato con Farmaceutica in co-routing.
3. Monitorare i nuovi alias generici ("ristrutturazione", "cantiere",
   "donazione") per eventuali falsi positivi su future batterie.
