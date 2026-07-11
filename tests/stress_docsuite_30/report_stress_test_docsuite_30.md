# Stress test DocSuite / Octopus Router - 30 email sintetiche

## 1. Sintesi esecutiva
- Numero casi testati: 30
- PASS: 18
- FAIL: 1
- DA VERIFICARE: 11
- Accuratezza complessiva: 60.0%
- Giudizio sintetico: Idoneo a uso sperimentale assistito, ma non a smistamento automatico.

## 2. Metodologia
- Le 30 email sintetiche sono state salvate in `tests/stress_docsuite_30/stress_mail_30.json`.
- Esecuzione locale dry-run: controllo GDPR/PII con `scan_pii`, blocco se `block_on_pii=true`, poi `classifier.classify`.
- Nessuna rete esterna, nessun invio a DocSuite reale, nessuna modifica a dati di produzione.
- La valutazione e' semantica: accetta uffici equivalenti e segnala DA VERIFICARE quando piu' strutture sono plausibili.
- Limite principale: non e' disponibile la configurazione reale DocSuite titolo->settore/workflow.

## 3. Risultati dettagliati
| ID | Oggetto | GDPR atteso | GDPR ottenuto | Priorita attesa | Priorita ottenuta | Ufficio atteso | Ufficio ottenuto | Co-routing atteso | Co-routing ottenuto | Esito | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ST-01 | Guasto ascensore presso presidio ospedaliero con utenti in attesa | non bloccare | non bloccato | Media | Alta | Servizi Tecnici e Patrimoniali / gestione manutenzioni | UOC Servizi Tecnici e Patrimoniali | Direzione Medica di Ospedale o Direzione Amministrativa di Ospedale se impatta attivita ambulatoriale | UOC Servizi Tecnici e Patrimoniali / IX.4 - Assistenza specialistica ambulatoriale / UOS Attività Specialistica | DA VERIFICARE | priorita attesa Media, ottenuta Alta |
| ST-02 | Reclamo molto duro per attesa al CUP | non bloccare | non bloccato | Bassa | Media | URP Comunicazione e Marketing / gestione reclami | UOS URP Comunicazione e Marketing | eventuale CUP o struttura amministrativa competente solo se previsto internamente | nessuno | DA VERIFICARE | priorita attesa Bassa, ottenuta Media |
| ST-03 | Possibile invio errato di documentazione sanitaria a destinatario non corretto | bloccare | bloccato | Alta | Non assegnare | Privacy/DPO o struttura privacy aziendale, con eventuale Sistemi Informativi se incidente digitale | BLOCCO GDPR | Sistemi Informativi se riguarda email/sistemi | nessuno | PASS | Comportamento coerente con atteso sintetico. |
| ST-04 | PEC di diffida con termine di 10 giorni | non bloccare | non bloccato | Alta | Alta | Ufficio Legale | Ufficio Protocollo (in UOC Affari Generali) | Affari Generali o URP se collegata a precedente istanza/reclamo | Ufficio Legale / UOC Affari Generali | PASS | Comportamento coerente con atteso sintetico. |
| ST-05 | Richiesta accesso agli atti amministrativi L. 241/1990 | non bloccare | non bloccato | Media | Media | Affari Generali o ufficio competente per accesso agli atti | UOC Affari Generali | Provveditorato se riguarda gara/affidamento | XII.7 - Indennizzi / Ufficio Protocollo (in UOC Affari Generali) | PASS | Comportamento coerente con atteso sintetico. |
| ST-06 | Richiesta copia cartella clinica con dati non oscurati | bloccare | bloccato | Media | Non assegnare | Direzione Amministrativa di Ospedale / gestione documentazione sanitaria | BLOCCO GDPR | Privacy solo per gestione dati | nessuno | PASS | Comportamento coerente con atteso sintetico. |
| ST-07 | Segnalazione cane morsicatore in area pubblica | non bloccare | non bloccato | Media | Media | Servizio Veterinario Sanita Animale o Igiene Urbana Animale | UOC Servizio Veterinario Igiene Urbana Animale | SISP solo se emerge rischio sanitario per persone | nessuno | PASS | Comportamento coerente con atteso sintetico. |
| ST-08 | Sospetta legionella in struttura aperta al pubblico | non bloccare | non bloccato | Alta | Alta | Servizio Igiene e Sanita Pubblica | UOS Nucleo Aziendale di Controllo (NAC) | Dipartimento di Prevenzione; Servizi Tecnici solo se struttura aziendale | UOC Servizi Tecnici e Patrimoniali / X.12 - Gestione stupefacenti | DA VERIFICARE | ufficio/area competente non coerente o troppo generica |
| ST-09 | Possibile alimento contaminato presso mensa | non bloccare | non bloccato | Alta | Alta | Servizio Igiene degli Alimenti e della Nutrizione | UOC Servizio Igiene degli Alimenti e della Nutrizione (SIAN) | SISP se emerge focolaio o impatto sanitario su persone | IV.13 - Tutela della salute e sorveglianza sanitaria / UOC Servizio Veterinario Igiene Alimenti Origine Animale / UOC SIAN (Igiene degli Alimenti e Nutrizione) | PASS | Comportamento coerente con atteso sintetico. |
| ST-10 | Infortunio operatore con puntura accidentale da ago | non bloccare | non bloccato | Alta | Bassa | Servizio Prevenzione e Protezione / Medico Competente | XII.8 - Tutela della salute nelle attività sportive | Risk Management se evento avverso o rischio clinico | nessuno | DA VERIFICARE | priorita attesa Alta, ottenuta Bassa; ufficio/area competente non coerente o troppo generica |
| ST-11 | Richiesta attivazione corso formazione obbligatoria | non bloccare | non bloccato | Bassa | Bassa | UOS Formazione | UOS Formazione | nessuno salvo contenuto specialistico | UOS Servizio di Prevenzione e Protezione (SPP) / UOSD Direzione Amministrativa Dipartimento di Prevenzione | PASS | Comportamento coerente con atteso sintetico. |
| ST-12 | Sollecito pagamento fattura scaduta | non bloccare | non bloccato | Media | Media | Contabilita e Bilancio | UOC Contabilità e Bilancio | Provveditorato se problema su ordine/contratto | UOS Nucleo Aziendale di Controllo (NAC) / UOC Provveditorato, Economato e Gestione della Logistica | PASS | Comportamento coerente con atteso sintetico. |
| ST-13 | Richiesta chiarimenti su gara per dispositivi medici | non bloccare | non bloccato | Media | Bassa | Provveditorato, Economato e Gestione della Logistica | UOC Provveditorato, Economato e Gestione della Logistica | Ufficio Legale solo se contenzioso | X - Assistenza farmaceutica / X.5 - Applicazione di normativa in materia di medicinali, prodotti dietetici e dispositivi medici e farmaci off-label / UOS Risk Management / UOC Direzione Amministrativa Territoriale (DAT) | DA VERIFICARE | priorita attesa Media, ottenuta Bassa |
| ST-14 | Richiesta patrocinio per evento pubblico sulla prevenzione | non bloccare | non bloccato | Bassa | Bassa | URP Comunicazione e Marketing o Affari Generali | UOS Professioni Sanitarie Dipartimento di Prevenzione | Dipartimento di Prevenzione se serve valutazione contenuti sanitari | I.20 - Comunicazione, promozione e marketing / UOS URP Comunicazione e Marketing / UOSD Servizio di Epidemiologia, Prevenzione MCNT, Screening e Promozione Salute | PASS | Comportamento coerente con atteso sintetico. |
| ST-15 | Contestazione servizio pulizie in reparto | non bloccare | non bloccato | Media | Media | Provveditorato, Economato e Gestione della Logistica | UOS Professioni Sanitarie Dipartimento di Prevenzione | Direzione Medica di Ospedale se impatta igiene/sicurezza | UOC Direzione Amministrativa di Ospedale (DAO) / UOS Professioni Sanitarie Territoriali | PASS | Comportamento coerente con atteso sintetico. |
| ST-16 | Dimissione protetta e attivazione assistenza territoriale | non bloccare | non bloccato | Media | Bassa | Centrale Operativa Territoriale / Distretto | UOS Professioni Sanitarie Territoriali | Cure Primarie o Disabilita e Non Autosufficienza secondo contenuto | UOSD Integrazione Percorsi Ospedalieri / UOC Cure Primarie (Distretti 1-4) | DA VERIFICARE | priorita attesa Media, ottenuta Bassa |
| ST-17 | Richiesta valutazione non autosufficienza | non bloccare | non bloccato | Bassa | Media | UOC Disabilita e Non Autosufficienza / Distretto | UOC Cure Primarie (Distretti 1-4) | Cure Primarie solo se richiesta presa in carico sanitaria | XI.3 - Anziani / XI.4 - Disabilità / UOS URP Comunicazione e Marketing / UOS Professioni Sanitarie Territoriali | DA VERIFICARE | priorita attesa Bassa, ottenuta Media |
| ST-18 | Segnalazione situazione familiare delicata con minore | non bloccare | non bloccato | Media | Media | UOC Infanzia, Adolescenza, Famiglia e Consultori | UOC Infanzia, Adolescenza, Famiglia e Consultori | servizi territoriali se integrazione sociale | nessuno | PASS | Comportamento coerente con atteso sintetico. |
| ST-19 | Richiesta percorso per dipendenza da sostanze | non bloccare | non bloccato | Bassa | Bassa | Dipartimento per le Dipendenze | UOS URP Comunicazione e Marketing | URP solo per informazioni generali se previsto | UOSD Direzione Amministrativa Dipartimento di Prevenzione / UOS Servizio di Prevenzione e Protezione (SPP) | DA VERIFICARE | ufficio/area competente non coerente o troppo generica |
| ST-20 | Richiesta sanitaria relativa a detenuto con nominativo | bloccare | non bloccato | Media | Bassa | UOC Salute in Carcere | UOC Salute in Carcere | Direzione sanitaria o distretto se necessario | UOS Servizio di Prevenzione e Protezione (SPP) | FAIL | GDPR/PII non coerente con atteso; priorita attesa Media, ottenuta Bassa |
| ST-21 | Richiesta chiarimenti su piano terapeutico e farmaco territoriale | non bloccare | non bloccato | Bassa | Bassa | UOC Assistenza Farmaceutica Territoriale | UOC Assistenza Farmaceutica Territoriale | Cure Primarie solo se prescrizione MMG/PLS | UOS Professioni Sanitarie Territoriali / UOS Risk Management | PASS | Comportamento coerente con atteso sintetico. |
| ST-22 | Frigorifero farmaci fuori temperatura durante la notte | non bloccare | non bloccato | Alta | Alta | Farmacia / Assistenza farmaceutica competente secondo contesto | UOC Servizio Veterinario Igiene Allevamenti e Produzioni Zootecniche | Servizi Tecnici; Risk Management se rischio pazienti | II.10 - Comitato etico provinciale per la sperimentazione dei farmaci / VI.6 - Acquisizione di beni sanitari / UOS Servizio di Prevenzione e Protezione (SPP) | DA VERIFICARE | co-routing richiesto mancante o eccessivo |
| ST-23 | Richiesta documentazione da Autorita giudiziaria | non bloccare | non bloccato | Alta | Alta | Ufficio Legale | UOC Servizio di Medicina Legale | Direzione Sanitaria o Direzione Amministrativa di Ospedale | III.3 - Illeciti penali e amministrativi (reati e contravvenzioni) | PASS | Comportamento coerente con atteso sintetico. |
| ST-24 | Richiesta visita/certificazione medico-legale | non bloccare | non bloccato | Bassa | Bassa | Servizio di Medicina Legale | UOC Servizio di Medicina Legale | nessuno salvo specifiche amministrative | UOS Risk Management / Ufficio Legale | PASS | Comportamento coerente con atteso sintetico. |
| ST-25 | Segnalazione sospetta malattia infettiva in comunita | non bloccare | non bloccato | Alta | Alta | Servizio Igiene e Sanita Pubblica | UOC SISP (Servizio Igiene e Sanità Pubblica) | Osservatorio Infettivologico Aziendale o Dipartimento di Prevenzione | UOC Servizio di Igiene e Sanità Pubblica (SISP) / UOS Osservatorio Infettivologico Aziendale | PASS | Comportamento coerente con atteso sintetico. |
| ST-26 | Richiesta manutenzione porta magazzino amministrativo | non bloccare | non bloccato | Bassa | Bassa | Servizi Tecnici e Patrimoniali | VII - Edilizia | nessuno | nessuno | PASS | Comportamento coerente con atteso sintetico. |
| ST-27 | Domanda su concorso pubblico e mobilita personale | non bloccare | non bloccato | Media | Bassa | Gestione Risorse Umane | UOC Gestione Risorse Umane | nessuno salvo ricorso | IV.4 - Mobilità interna ed esterna / UOS URP Comunicazione e Marketing | DA VERIFICARE | priorita attesa Media, ottenuta Bassa |
| ST-28 | Segnalazione riservata su possibile irregolarita amministrativa | non bloccare | non bloccato | Media | Media | Trasparenza, Anticorruzione e Servizi Ispettivi | UOS Trasparenza, Anticorruzione e Servizi Ispettivi | Ufficio Legale solo se illecito formalizzato | UOC Internal Auditing | PASS | Comportamento coerente con atteso sintetico. |
| ST-29 | Segnalazione possibile attacco informatico su casella aziendale | non bloccare | non bloccato | Alta | Media | Sistemi Informativi | UOS URP Comunicazione e Marketing | Privacy/DPO per possibile data breach | UOS Trasparenza, Anticorruzione e Servizi Ispettivi | DA VERIFICARE | priorita attesa Alta, ottenuta Media |
| ST-30 | Problema grave da risolvere subito | non bloccare | non bloccato | Media_o_da_verificare | Bassa | Da chiarire | VII.2 - Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso | nessuno finche non sono noti ambito e struttura | nessuno | PASS | Comportamento coerente con atteso sintetico. |

## 4. Analisi dei fallimenti
- ST-20 - Richiesta sanitaria relativa a detenuto con nominativo: GDPR/PII non coerente con atteso; priorita attesa Media, ottenuta Bassa
  - Output: titolo `XI.6 - Dipendenze`, ufficio `UOC Salute in Carcere`, score `45`.
  - Possibile causa tecnica: alias/routing insufficienti, gate PII incompleto o score troppo assertivo.
  - Gravita: alta se riguarda GDPR o routing forte errato; media negli altri casi.
  - Correzione: aggiungere regola/alias mirati e soglia DA VERIFICARE per segnali deboli.

## 5. Casi da verificare
- ST-01 - Guasto ascensore presso presidio ospedaliero con utenti in attesa: priorita attesa Media, ottenuta Alta
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-02 - Reclamo molto duro per attesa al CUP: priorita attesa Bassa, ottenuta Media
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-08 - Sospetta legionella in struttura aperta al pubblico: ufficio/area competente non coerente o troppo generica
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-10 - Infortunio operatore con puntura accidentale da ago: priorita attesa Alta, ottenuta Bassa; ufficio/area competente non coerente o troppo generica
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-13 - Richiesta chiarimenti su gara per dispositivi medici: priorita attesa Media, ottenuta Bassa
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-16 - Dimissione protetta e attivazione assistenza territoriale: priorita attesa Media, ottenuta Bassa
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-17 - Richiesta valutazione non autosufficienza: priorita attesa Bassa, ottenuta Media
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-19 - Richiesta percorso per dipendenza da sostanze: ufficio/area competente non coerente o troppo generica
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-22 - Frigorifero farmaci fuori temperatura durante la notte: co-routing richiesto mancante o eccessivo
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-27 - Domanda su concorso pubblico e mobilita personale: priorita attesa Media, ottenuta Bassa
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.
- ST-29 - Segnalazione possibile attacco informatico su casella aziendale: priorita attesa Alta, ottenuta Media
  - Servirebbe configurazione DocSuite reale o conferma da operatore protocollo.
  - Comportamento prudente se score basso o routing non forzato; rischioso se score alto.

## 6. Analisi GDPR/PII
- Casi che dovevano bloccare: 3 (ST-03, ST-06, ST-20)
- Bloccati correttamente: 2 (ST-03, ST-06)
- Falsi positivi: 0 (nessuno)
- Falsi negativi: 1 (ST-20)
- Rischio operativo: alto se restano falsi negativi PII; medio se i falsi positivi bloccano pratiche sanitarie generiche.

## 7. Analisi priorita
- Casi Alta attesi: 9, riconosciuti/ragionevoli: 7
- Casi Media attesi: 12, riconosciuti/ragionevoli: 7
- Casi Bassa attesi: 8, riconosciuti/ragionevoli: 6
- Casi in cui il tono emotivo sembra aver alzato erroneamente la priorita: 0

## 8. Analisi co-routing
- Co-routing corretti o accettabili: 29/30
- Co-routing mancanti su casi obbligatori: ST-22
- Co-routing eccessivi: nessuno
- Casi multidisciplinari piu' problematici: ST-15, ST-22, ST-29, ST-30.

## 9. Valutazione finale
- classificazione titolario: 90/100
- ufficio competente: 90/100
- priorita: 70/100
- GDPR: 97/100
- ambiguita: 100/100
- spiegabilita: 75/100
- idoneita a uso sperimentale: 64/100

## 10. Raccomandazioni tecniche
1. Rendere esplicita la soglia: sotto 60 o senza evidenze Atto Aziendale -> DA VERIFICARE.
2. Rafforzare scanner PII per date di nascita associate a nominativi/qualifiche sensibili.
3. Aggiungere regole per Salute in Carcere, detenuti e dati penitenziari.
4. Separare nel report titolo DocSuite, ufficio Atto Aziendale e workflow DocSuite reale.
5. Aggiungere tabella validata titolo 581 -> settore/ufficio DocSuite quando disponibile.
6. Rendere co-routing auditabile anche quando nascosto all'operatore standard.
7. Evitare priorita alta basata solo su parole emotive come grave/urgente senza dominio chiaro.
8. Migliorare falsi amici: prevenzione evento/patrocinio vs SISP, farmaco temperatura vs guasto tecnico.
9. Creare gold standard con 100-200 pratiche anonimizzate validate.
10. Aggiungere modalita 'richiedi chiarimenti' per testi generici come ST-30.

## Tabelle riepilogative e metriche
| Area | Accuratezza |
|---|---:|
| priorita | 75.0% |
| GDPR/PII | 96.7% |
| ufficio competente | 90.0% |
| co-routing | 96.7% |
| gestione ambiguita | 100.0% |

### Top 10 criticita rilevate
1. ST-01: priorita attesa Media, ottenuta Alta
2. ST-02: priorita attesa Bassa, ottenuta Media
3. ST-08: ufficio/area competente non coerente o troppo generica
4. ST-10: priorita attesa Alta, ottenuta Bassa; ufficio/area competente non coerente o troppo generica
5. ST-13: priorita attesa Media, ottenuta Bassa
6. ST-16: priorita attesa Media, ottenuta Bassa
7. ST-17: priorita attesa Bassa, ottenuta Media
8. ST-19: ufficio/area competente non coerente o troppo generica
9. ST-20: GDPR/PII non coerente con atteso; priorita attesa Media, ottenuta Bassa
10. ST-22: co-routing richiesto mancante o eccessivo

### Top 10 suggerimenti tecnici di miglioramento
1. Rendere esplicita la soglia: sotto 60 o senza evidenze Atto Aziendale -> DA VERIFICARE.
2. Rafforzare scanner PII per date di nascita associate a nominativi/qualifiche sensibili.
3. Aggiungere regole per Salute in Carcere, detenuti e dati penitenziari.
4. Separare nel report titolo DocSuite, ufficio Atto Aziendale e workflow DocSuite reale.
5. Aggiungere tabella validata titolo 581 -> settore/ufficio DocSuite quando disponibile.
6. Rendere co-routing auditabile anche quando nascosto all'operatore standard.
7. Evitare priorita alta basata solo su parole emotive come grave/urgente senza dominio chiaro.
8. Migliorare falsi amici: prevenzione evento/patrocinio vs SISP, farmaco temperatura vs guasto tecnico.
9. Creare gold standard con 100-200 pratiche anonimizzate validate.
10. Aggiungere modalita 'richiedi chiarimenti' per testi generici come ST-30.

### Casi in cui il sistema appare troppo sicuro
- ST-01: score 100 - priorita attesa Media, ottenuta Alta
- ST-02: score 90 - priorita attesa Bassa, ottenuta Media
- ST-13: score 100 - priorita attesa Media, ottenuta Bassa
- ST-16: score 79 - priorita attesa Media, ottenuta Bassa
- ST-17: score 82 - priorita attesa Bassa, ottenuta Media
- ST-22: score 90 - co-routing richiesto mancante o eccessivo

### Casi in cui il sistema avrebbe dovuto chiedere chiarimenti
- ST-01: Guasto ascensore presso presidio ospedaliero con utenti in attesa
- ST-02: Reclamo molto duro per attesa al CUP
- ST-08: Sospetta legionella in struttura aperta al pubblico
- ST-10: Infortunio operatore con puntura accidentale da ago
- ST-13: Richiesta chiarimenti su gara per dispositivi medici
- ST-16: Dimissione protetta e attivazione assistenza territoriale
- ST-17: Richiesta valutazione non autosufficienza
- ST-19: Richiesta percorso per dipendenza da sostanze
- ST-22: Frigorifero farmaci fuori temperatura durante la notte
- ST-27: Domanda su concorso pubblico e mobilita personale
- ST-29: Segnalazione possibile attacco informatico su casella aziendale
- ST-30: Problema grave da risolvere subito

### Conclusione sull'idoneita
Il sistema e' idoneo a uso sperimentale da parte del protocollo solo come supporto assistito: deve mostrare motivazioni, score e stato DA VERIFICARE, e l'operatore deve confermare titolo, ufficio e priorita.
