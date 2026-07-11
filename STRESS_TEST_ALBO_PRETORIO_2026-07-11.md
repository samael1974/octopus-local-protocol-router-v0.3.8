# Stress test Octopus su dati reali — Albo Pretorio ULSS 9

**Data test:** 11/07/2026
**Fonte dati:** Albo Online ULSS 9 (`alboonline-aulss9.cegekaservices.com`) — 39 atti reali (delibere DG + determine) pubblicati l'8–9 luglio 2026.
**Motore:** Octopus v0.3.8 in **modalità titolario** (classificazione al Titolo/Classe, delibera 581/2026). KB in DB: 177 voci, 1162 keyword.
**Metodo:** l'oggetto reale di ogni atto è stato passato a `classify()`. Il titolo restituito è confrontato con un titolo atteso.

> ⚠️ **Caveat metodologico (importante).** Il titolo atteso è un **gold standard proxy**: l'ho assegnato io in base al titolario 581/2026, **non** è la classificazione ufficiale del protocollo ULSS 9 (l'Albo non pubblica il codice di titolario). Le percentuali sono quindi indicative dell'ordine di grandezza, non una misura certificata. Per una misura vera serve il confronto con la classificazione realmente attribuita dal protocollo.

---

## Risultati sintetici

| Esito | N. | % |
|---|---|---|
| CORRETTO (titolo/area primaria giusta) | 14 | 36% |
| PLAUSIBILE (area accettabile / ambiguità di asse) | 7 | 18% |
| ERRATO o MISS (nessun candidato) | 18 | 46% |
| **Accuratezza stretta** (solo CORRETTO) | | **36%** |
| **Accuratezza ampia** (CORRETTO+PLAUSIBILE) | | **54%** |

**Dato più critico:** **8 errori ad alta confidenza** (score ≥ 80). Sono i più pericolosi perché l'operatore tenderebbe a fidarsi di un suggerimento sbagliato ma "sicuro".

### Confronto con i dataset interni (stesso motore, stesso giorno)

| Suite | Esito |
|---|---|
| Regressione titolario 581 (pytest) | 19/19 pass |
| Protocol stress (curato) | 11/11 pass |
| DocSuite compat (curato) | 8/8 pass |
| Incoming mail batch02 (curato) | 17/20 pass, 0 fail |
| **Albo Pretorio reale (questo test)** | **~36–54%** |

**Inferenza:** il divario tra dataset curati (≈100%) e dati reali (≈36–54%) misura l'**overfitting della KB** agli scenari con cui è stata costruita. Su testo amministrativo reale, non addestrato, la precisione cala nettamente.

---

## Errori sistematici individuati (con priorità di fix)

1. **Concorsi / assunzioni / avvisi pubblici → VI.12 "Partecipazioni e investimenti"** (atti 888, 862, alta conf.). "Avviso pubblico… per titoli" dovrebbe andare a IV (personale). Errore ricorrente e ad alta confidenza → **fix prioritario**.

2. **Smart working / lavoro agile → I.22** invece di IV (atti 894, 877). Manca la keyword "lavoro agile/smart working" mappata al personale.

3. **Contenzioso / sinistri / ricorsi (Cassazione, Tribunale) → MISS o IV.2** (atti 889, 865, 880). Titolo affari legali/contenzioso non coperto: 3 dei 3 sinistri finiscono male, uno con alta confidenza sbagliata (880 → "Assunzioni").

4. **Incarichi dirigenziali → incoerenti.** A volte IV.8 corretto (867), a volte II.4 / I.2 sbagliati (891, 884, 874) a seconda della UOC citata nell'oggetto. Il motore si aggancia al nome della struttura anziché all'atto (conferimento incarico).

5. **Dispositivi/forniture sanitarie → farmaceutica.** "Dispositivi per prelievi" → X.10 (895). Confusione tra provveditorato (VI) e farmaceutica (X).

6. **Informatica/impianti → assistenza ospedaliera.** Spostamento server di laboratorio → VIII (1308) invece di VII/sistemi informativi.

### Ambiguità legittima (non "bug", ma scelta di asse)
Diversi PLAUSIBILI sono atti HR il cui contenuto è clinico/tecnico: incarico a veterinario → XII.12 (892, 883), incarico salute mentale → XI.5 (881), incarico provveditorato → VI (873). Qui il titolo "giusto" dipende dalla convenzione del protocollo: si classifica l'**atto** (IV, conferimento incarico) o il **contenuto** (la materia)? È esattamente l'asse classificazione-vs-smistamento già noto. **Va deciso e reso esplicito**, altrimenti non è misurabile.

---

## Distribuzione reale degli atti (osservazione)
Il campione reale è dominato da: **acquisti/forniture**, **incarichi e concorsi del personale**, **atti legali/sinistri**, **provvedimenti farmaceutici**. Proprio le categorie 1–4 sopra. La KB è invece ricca su scenari clinico-assistenziali e di segnalazione: c'è un **disallineamento tra ciò su cui la KB è forte e ciò che l'Albo produce davvero**.

---

## Prossimi passi consigliati (operativi)
1. **Fix ad alto ritorno:** rimappare "avviso pubblico/concorso/assunzione/incarico dirigenziale" → IV, e "lavoro agile/smart working" → IV. Aggiungere un titolo per **contenzioso/sinistri**. Questi 3 interventi recuperano ~8 atti.
2. **Regola anti-confidenza:** abbassare lo score quando il match nasce da una singola keyword secondaria (es. nome di struttura), per non produrre errori "sicuri".
3. **Decidere l'asse** per gli atti HR a contenuto clinico e codificarlo nei test.
4. **Gold standard vero:** far etichettare al protocollo 30–50 atti reali già classificati, e rifare la misura su base certa.
5. Ripetere questo stress test dopo i fix per verificare il guadagno.

---

# AGGIORNAMENTO — misura sull'intera popolazione (156 atti reali)

Estesa la prova a **tutti i 156 atti** oggi presenti sull'Albo (delibere DG + determine, giu–lug 2026). Qui non uso un gold standard manuale (impraticabile e soggettivo su 156), ma **detector oggettivi**: per le categorie il cui titolo è inequivocabile confronto la categoria evidente dell'oggetto con il Titolo previsto dal motore. Metrica riproducibile e non arbitraria.

## Metriche sulla popolazione (156)

| Indicatore | Valore |
|---|---|
| Atti classificati | 156 |
| MISS (nessun candidato) | 4 (3%) |
| Score alto ≥ 80 | 84 (54%) |
| Score basso < 50 | 38 (24%) |
| Score medio | 74 |

## Detector oggettivi di errore (categorie a titolo inequivocabile)

| Categoria evidente | N. atti | Errati | Errore |
|---|---|---|---|
| PERSONALE (assunzioni, concorsi, incarichi, cessazioni, permessi, smart working → **Titolo IV**) | 74 | 32 | **43%** |
| ACQUISTI (aggiudicazioni, forniture, affidamenti, appalti → VI/V) | 28 | 20 | 71% |
| LEGALE (sinistri, ricorsi, contenzioso) | 6 | 4 | 67% |
| **Copertura totale** | **108/156 (69%)** | 56 | **52%** |

**Accuratezza oggettiva sulle categorie evidenti: 48%** (56 errori su 108).

### Lettura critica dei numeri (onestà metodologica)
- Il **43% del PERSONALE** è il dato più solido e più grave: il personale è la **categoria singola più numerosa** dell'Albo (74 atti su 156, il 47%), e quasi la metà **esce dal Titolo IV**. Assunzioni e concorsi finiscono su `VI.12 Partecipazioni/investimenti`; incarichi dirigenziali su `II.4`, `V`, `XII.12` a seconda della struttura citata; smart working su `I.22`.
- Il **71% degli ACQUISTI è sovrastimato**: il mio detector considera "giusto" solo VI/V, ma un acquisto di **farmaco** può legittimamente andare a `X` (assistenza farmaceutica) e un acquisto **informatico/PNRR** a titoli di servizi/digitale. Parte di questi non sono errori veri ma ambiguità di titolo. Va letto come "molti acquisti non vanno al provveditorato", non come "71% sbagliati".
- **54% degli atti ha score ≥ 80**: il motore è **confidente sulla maggioranza**, ma — come mostrano gli esempi — spesso confidente e sbagliato. È il rischio operativo principale.

## Conclusione consolidata
Le due prove indipendenti (39 e 156 atti reali) convergono: sui documenti reali dell'Albo l'accuratezza è nell'ordine del **~48–54%**, contro il ~100% dei dataset interni. Il collo di bottiglia non è marginale: è il **cuore della produzione dell'Albo** (personale, acquisti, contenzioso). I fix su queste tre famiglie sono quindi ad altissimo ritorno.

---

# FIX v0.4 — risultati DOPO le modifiche (stessa popolazione 156)

Implementate 4 regole nel classificatore (`classifier.py`), sullo stesso schema delle regole esistenti, dopo lo stress test:
1. **Reclutamento/incarichi → Titolo IV** (`personale_reclutamento_rule`): avviso pubblico/interno, concorso, assunzione, copertura posti, incarico dirigenziale, struttura semplice/complessa → boost IV.1/IV.2/IV.8.1; penalità su `VI.12 Partecipazioni e investimenti` (falso amico).
2. **Cessazioni/recessi → IV.11** (`cessazione_rapporto_rule`): risoluzione rapporto, recesso, dimissioni volontarie, quiescenza, APE sociale.
3. **Lavoro agile/smart working → IV.5** (`smartworking_rule`): penalità su `I.22`.
4. **Contenzioso/sinistri → Titolo III** (`contenzioso_rule`/`sinistri_rule`): sinistro, GSRC, Cassazione, transattiva, ricorso, procedimento penale → III.1/III.2.

## Prima → Dopo (detector oggettivi, 156 atti)

| Indicatore | Prima (v0.3.9) | Dopo (v0.4) | Δ |
|---|---|---|---|
| **Accuratezza su categorie evidenti** | 48% | **64%** | **+16 pt** |
| Errore PERSONALE (74 atti) | 43% | **24%** | −19 pt |
| Errore LEGALE (6 atti) | 67% | **17%** | −50 pt |
| MISS (nessun candidato) | 4 | **1** | −3 |
| Score medio | 74 | 82 | +8 |

**Regressione:** nessuna. Suite titolario 581: **18/19 pass** identico al baseline (l'unico rosso, `test_multidisciplinare`, fallisce anche sul codice originale in questo ambiente → preesistente, non causato dai fix).

## Cosa resta aperto (onestà)
- **Acquisti 71% invariato:** non toccato. Il detector è comunque troppo severo (farmaci→X, informatica/PNRR→I.6/VII sono titoli difendibili), quindi non è un vero 71% di errori.
- **Incarichi dirigenziali con nome di struttura forte** (es. "UOS ... Contabilità/Provveditorato") a volte vincono ancora su IV.8.1 (atti 874→II.4, 873→VI, 890→V). Migliorabile alzando il boost o penalizzando il falso amico, ma con rischio: rimandato.
- **Ambiguità di asse** (incarico a veterinario→XII, a psicologo salute mentale→XI): resta la scelta di fondo "atto vs materia", da decidere e codificare.

## Riproducibilità
Script e dati: `data/stress_tests/albo_reale_risultati.json` e `albo_reale_valutato.json` (campione 39 con giudizi), `albo156_risultati.json` (popolazione 156, output grezzo). Parser+detector: `parse_and_run.py`. Nuove regole in `classifier.py` (cercare `v0.4`). Motore in modalità titolario (config attuale).
