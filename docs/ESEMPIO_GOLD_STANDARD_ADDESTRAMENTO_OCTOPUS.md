# Esempio fittizio di file per addestramento e validazione Octopus

Questo documento mostra come redigerei un file di riferimento per calibrare
Octopus durante la transizione a DocSuite.

Importante: non e' un file con dati reali. Serve come modello. In produzione
ogni riga dovrebbe essere validata da un operatore protocollo o da un referente
competente.

## Scopo

Il file non deve insegnare a Octopus una risposta "a memoria". Deve creare un
gold standard, cioe' un insieme di casi gia' decisi correttamente da persone
esperte, contro cui misurare:

- classificazione titolario DocSuite;
- ufficio competente da Atto Aziendale o prassi locale;
- priorita operativa;
- gestione privacy/GDPR;
- co-routing;
- casi ambigui o da verificare;
- falsi amici da evitare.

## Regola base

Ogni caso deve separare chiaramente:

1. **Classificazione titolario DocSuite**
   Voce archivistica, es. `VII.2 - Manutenzione ordinaria...`.

2. **Ufficio competente**
   Struttura organizzativa o ufficio che deve lavorare la pratica, es.
   `UOC Servizi Tecnici e Patrimoniali`.

3. **Priorita**
   Valore operativo, non archivistico: `Bassa`, `Media`, `Alta`,
   `Non assegnare`.

4. **GDPR/PII**
   Indica se il testo deve essere bloccato prima del salvataggio o della
   classificazione.

5. **Validazione**
   `PASS`, `DA_VERIFICARE`, `FAIL` riguarda il test, non il documento.

## Formato consigliato

Il formato piu' robusto e' JSON, perche' permette campi annidati e piu'
uffici accettabili.

File di esempio creato:

```text
eval/gold_standard_octopus_esempio.json
```

## Campi consigliati

| Campo | Obbligatorio | Significato |
|---|---:|---|
| `id` | si | Identificativo stabile del caso |
| `scenario` | si | Famiglia pratica, es. tecnico, privacy, gare |
| `source_type` | si | email, PEC, testo, atto, allegato |
| `oggetto` | si | Oggetto anonimizzato o sintetico |
| `corpo` | si | Corpo anonimizzato o sintetico |
| `contains_synthetic_pii` | si | `true` se contiene PII fittizia da bloccare |
| `expected.titolario.codice` | si | Codice titolario atteso |
| `expected.titolario.voce` | si | Voce titolario attesa |
| `expected.titolario.accepted_alternatives` | no | Voci alternative accettabili |
| `expected.routing.primary_office` | si | Ufficio principale atteso |
| `expected.routing.accepted_primary_offices` | no | Uffici equivalenti accettabili |
| `expected.routing.co_routing` | no | Co-routing atteso |
| `expected.priority` | si | Priorita attesa |
| `expected.gdpr_action` | si | `bloccare`, `non_bloccare`, `da_verificare` |
| `expected.docsuite_subject` | no | Oggetto DocSuite suggerito ideale |
| `validation.false_friends` | no | Errori da evitare |
| `validation.pass_rule` | si | Criterio pratico per considerare il caso PASS |
| `validation.when_da_verificare` | no | Quando non forzare il risultato |
| `metadata.validated_by` | no | Chi ha validato il caso |
| `metadata.validation_status` | si | `bozza`, `validato`, `da_rivedere` |
| `metadata.notes` | no | Note della riunione o del responsabile |

## Esempio breve

```json
{
  "id": "GS-TEC-001",
  "scenario": "guasto_impianto_accessibilita",
  "source_type": "email",
  "oggetto": "Segnalazione ascensore fuori servizio",
  "corpo": "Si segnala ascensore fermo presso area ambulatoriale. Utenti con ridotta mobilita non riescono ad accedere alle visite.",
  "contains_synthetic_pii": false,
  "expected": {
    "titolario": {
      "codice": "VII.2",
      "voce": "Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso",
      "accepted_alternatives": ["VI.1", "VII"]
    },
    "routing": {
      "primary_office": "UOC Servizi Tecnici e Patrimoniali",
      "accepted_primary_offices": ["UOC Servizi Tecnici e Patrimoniali"],
      "co_routing": ["Direzione Amministrativa di Ospedale"],
      "co_routing_required": false
    },
    "priority": "Media",
    "gdpr_action": "non_bloccare",
    "docsuite_subject": "Richiesta ripristino ascensore fuori servizio presso area ambulatoriale"
  },
  "validation": {
    "false_friends": ["VIII - Assistenza ospedaliera", "IV.4 - Mobilita interna ed esterna", "UOC Sistemi Informativi"],
    "pass_rule": "PASS se titolario tecnico/manutentivo e routing principale ai Servizi Tecnici.",
    "when_da_verificare": "DA_VERIFICARE se il titolo resta padre ma il routing tecnico e' corretto."
  },
  "metadata": {
    "validation_status": "bozza",
    "validated_by": "da compilare",
    "notes": "Caso fittizio per calibrazione."
  }
}
```

## Come usarlo per Octopus

1. Preparare 100-200 casi anonimizzati o sintetici realistici.
2. Far validare ogni caso da chi conosce protocollo, titolario e prassi locale.
3. Eseguire Octopus su tutti i casi.
4. Confrontare output e atteso su metriche separate:
   - titolario;
   - ufficio principale;
   - co-routing;
   - priorita;
   - GDPR;
   - gestione ambiguita.
5. Correggere alias, falsi amici, soglie e regole.
6. Ripetere il test dopo ogni modifica importante.

## Cosa evitare

- Non inserire email reali non anonimizzate.
- Non mischiare ufficio competente e titolo archivistico nello stesso campo.
- Non considerare il titolo padre come PASS pieno se esiste una voce figlia.
- Non usare `Alta` solo per tono emotivo.
- Non usare un unico expected se piu' uffici sono realisticamente equivalenti.
- Non aggiornare Octopus forzando casi singoli: aggiungere regole generali.

## Variante CSV minima

Se serve un formato piu' semplice per Excel, usare almeno queste colonne:

```text
id;scenario;oggetto;corpo_anonimizzato;expected_titolario;expected_ufficio;expected_priority;expected_gdpr;expected_co_routing;false_friends;validation_status;note
```

Il JSON resta preferibile perche' gestisce meglio alternative accettabili e
co-routing multipli.
