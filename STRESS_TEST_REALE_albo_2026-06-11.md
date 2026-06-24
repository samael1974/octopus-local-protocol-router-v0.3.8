# Stress test reale — Albo ULSS 9 (atti protocollati, 11/06/2026)

Fonte: https://alboonline-aulss9.cegekaservices.com/ (219 atti). Oggetti verbatim.
Colonna "Octopus v0.3.2" = predizione sandbox (stesso codice/KB dell'installato).

| # | Atto | Oggetto (reale) | Octopus v0.3.2 | Atteso | Esito |
|---|------|-----------------|----------------|--------|-------|
| R1 | Det.1075 | Affidamento MEPA software WINWASTE tracciabilità rifiuti | Provveditorato | Sistemi Inf.+Provv. | ⚠️ co-routing IT mancante |
| R2 | Del.687 | Manutenzione sistema informativo MEDWARE | Sistemi Informativi | Sistemi Inf. | ✅ |
| R3 | Del.712 | PNRR cloud/digitalizzazione PA, Polo Strategico Naz. | Sistemi Informativi | Sistemi Inf. | ✅ |
| R4 | Det.1066 | Manutenzione impianti/cancelli Osp. Legnago | Servizi Tecnici e Patrimoniali | Tecnico | ✅ |
| R5 | Det.1081 | Rinnovo certificato antincendio Osp. Magalini | Provveditorato (++SPP) | Tecnico-Patrim. | ❌ primario |
| R6 | Del.704 | Aggiudicazione MEPA toner/drum Epson | Provveditorato | Provv. | ✅ |
| R7 | Del.696 | Selezione interna progressione economica personale | Controllo di Gestione | Risorse Umane | ❌ |
| R8 | Det.1090 | Congedo indennizzato L.151/2001 dipendente | Disabilità e Non Autosuff. | Risorse Umane | ❌ |
| R9 | Del.722 | Citazione in appello c/ sentenza Trib. Verona | Ufficio Legale (🟢 Bassa) | Legale (🔴) | ❌ priorità |
| R10 | Del.690 | Approvazione conti giudiziali agenti contabili | Contabilità e Bilancio | Contabilità | ✅ |

## Lacune emerse (da risolvere in un eventuale v0.3.3)
1. Alias HR assenti: congedo, permessi L.104/L.151, aspettativa, progressione
   economica, selezione interna, graduatorie → UOC Gestione Risorse Umane.
2. I verbi di acquisto ("affidamento diretto", "determina a contrarre") dominano
   il dominio tecnico (R5 antincendio → Provveditorato invece di Tecnico).
3. Lessico priorità: aggiungere "citazione, atto di citazione, appello, sentenza,
   tribunale, corte d'appello" alle spie ad alta criticità (atti giudiziari).

## Conferma esecuzione su localhost (v0.3.2 installata, KB 781 alias)

Eseguiti tutti i 10 atti nell'UI di Octopus a http://localhost:8501/.
Esiti UI **identici** alla predizione sandbox (parità motore↔app 10/10):
- R1 Provveditorato 66 🟢 · R2 Sistemi Inf. 70 🟢 (+DAO co) · R3 Sistemi Inf. 62 🟢
- R4 Servizi Tecnici 81 🟢 (+DAO co) · R5 Provveditorato 66 🟢 (+SPP co) · R6 Provveditorato 99 🟢
- R7 Controllo di Gestione 55 🟢 · R8 Disabilità 55 🟢 · R9 Ufficio Legale 83 🟢 · R10 Contabilità 55 🟢

Verdetto: routing primario corretto 6-7/10; 3 scostamenti (R5, R7, R8) + 1 priorità (R9).
Le 3 lacune sopra restano valide per un v0.3.3.
