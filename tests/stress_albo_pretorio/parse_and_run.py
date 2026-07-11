# -*- coding: utf-8 -*-
"""Parsa il testo grezzo Albo (2 pagine) -> classifica tutti i 156 atti -> metriche oggettive."""
import sys, os, re, json
sys.path.insert(0,'/tmp/octo'); os.chdir('/tmp/octo')
from classifier import classify

RAW = open('/tmp/octo/albo_raw.txt', encoding='utf-8').read()

# Ogni record: riga "<numpub> <numatto> <dd/mm/yyyy> <anno> <Tipo...>" poi riga OGGETTO poi riga "<data> <data> <pdf>"
lines = [l.rstrip() for l in RAW.splitlines()]
atti = []
i = 0
hdr = re.compile(r'^\d{7}\s+(\d+)\s+\d{2}/\d{2}/\d{4}\s+\d{4}\s+(Delibera Direttore Generale|Determina)\s*$')
for i, l in enumerate(lines):
    m = hdr.match(l)
    if m and i+1 < len(lines):
        num = m.group(1); tipo = 'Det' if 'Determ' in m.group(2) else 'Del'
        ogg = lines[i+1].strip()
        if ogg:
            atti.append((num, tipo, ogg))
# dedup per numero atto mantenendo primo
seen=set(); U=[]
for n,t,o in atti:
    if n not in seen: seen.add(n); U.append((n,t,o))
atti=U
print(f"ATTI PARSATI: {len(atti)}")

def area(code): return (code or "").split(" ")[0].split(".")[0].strip()

rows=[]
for num,tipo,ogg in atti:
    r=classify(ogg)
    top=r.get("ufficio_suggerito") or "(nessuno)"
    rows.append({"num":num,"tipo":tipo,"top":top,"area":area(top),
                 "score":r.get("score",0),"conf":r.get("confidence_label",""),"ogg":ogg})

n=len(rows)
miss=[x for x in rows if x["top"]=="(nessuno)"]
sc=[x["score"] for x in rows]
hi=[x for x in rows if x["score"]>=80]
lo=[x for x in rows if 0<x["score"]<50]

# ---- Detector oggettivi di errore sistematico (senza gold manuale) ----
def has(o,*ws):
    o=o.upper(); return any(w in o for w in ws)

# atti chiaramente di PERSONALE (dovrebbero -> IV)
pers_pat = lambda o: has(o,"ASSUNZIONE","CONCORSO","AVVISO PUBBLICO","AVVISO INTERNO","INCARICO DIRIGENZIALE",
                          "GRADUATORIA","COPERTURA DI","RISOLUZIONE RAPPORTO","RISOLUZIONE DEL RAPPORTO",
                          "SMART WORKING","LAVORO AGILE","CONGEDO","PERMESSI RETRIBUITI","ASPETTATIVA",
                          "DIMISSIONI","MOBILITA","COMANDO","TEMPO PARZIALE A TEMPO PIENO","CONFERIMENTO INCARICO")
# atti chiaramente di ACQUISTI/FORNITURE (-> VI in genere, o V liquidazione)
acq_pat = lambda o: has(o,"AGGIUDICAZIONE","FORNITURA","AFFIDAMENTO DIRETTO","PROCEDURA NEGOZIATA",
                        "DECISIONE A CONTRARRE","DELIBERA A CONTRARRE","DETERMINAZIONE A CONTRARRE","APPALTO","MEPA")
# atti legali/contenzioso (-> titolo affari legali)
leg_pat = lambda o: has(o,"SINISTRO","TRIBUNALE","CASSAZIONE","RICORSO","TRANSATTIVA","GIUDIZIO","PENALE","CTU","696 BIS","281")

def err_personale(x):
    return pers_pat(x["ogg"]) and x["area"]!="IV"
def err_acq(x):
    return acq_pat(x["ogg"]) and not pers_pat(x["ogg"]) and x["area"] not in ("VI","V")
def err_leg(x):
    return leg_pat(x["ogg"]) and (x["top"]=="(nessuno)" or x["area"] in ("IV","XII","VI","IX","XI"))

P=[x for x in rows if pers_pat(x["ogg"])]
A=[x for x in rows if acq_pat(x["ogg"]) and not pers_pat(x["ogg"])]
L=[x for x in rows if leg_pat(x["ogg"])]
eP=[x for x in P if err_personale(x)]
eA=[x for x in A if err_acq(x)]
eL=[x for x in L if err_leg(x)]

print(f"\n=== POPOLAZIONE (156 reali) ===")
print(f"MISS (nessun candidato):      {len(miss):>3} ({len(miss)/n*100:.0f}%)")
print(f"Score alto (>=80):            {len(hi):>3} ({len(hi)/n*100:.0f}%)")
print(f"Score basso (<50, non miss):  {len(lo):>3} ({len(lo)/n*100:.0f}%)")
print(f"Score medio:                  {sum(sc)/n:.0f}")

print(f"\n=== DETECTOR OGGETTIVI DI ERRORE (categoria evidente vs titolo previsto) ===")
print(f"PERSONALE  (atteso Titolo IV): {len(P):>3} atti | errati (non IV): {len(eP):>3}  -> err {len(eP)/max(len(P),1)*100:.0f}%")
print(f"ACQUISTI   (atteso VI/V):      {len(A):>3} atti | errati:          {len(eA):>3}  -> err {len(eA)/max(len(A),1)*100:.0f}%")
print(f"LEGALE     (contenzioso):      {len(L):>3} atti | errati/miss:     {len(eL):>3}  -> err {len(eL)/max(len(L),1)*100:.0f}%")
cov = len(P)+len(A)+len(L)
print(f"\nCopertura categorie evidenti: {cov}/{n} atti ({cov/n*100:.0f}%)")
tot_err = len(eP)+len(eA)+len(eL)
print(f"Errori oggettivi su categorie evidenti: {tot_err}/{cov} ({tot_err/max(cov,1)*100:.0f}%)")
print(f"Accuratezza oggettiva su categorie evidenti: {(cov-tot_err)/max(cov,1)*100:.0f}%")

# esempi di errori ad alta confidenza fra le categorie evidenti
print(f"\n=== ESEMPI ERRORI AD ALTA CONFIDENZA (score>=80) ===")
ex=[x for x in (eP+eA+eL) if x["score"]>=80][:12]
for x in ex:
    print(f"  {x['num']}|sc{x['score']}|{x['top'][:26]:<26}| {x['ogg'][:60]}")

json.dump(rows, open('/tmp/octo/data/stress_tests/albo156_risultati.json','w'), ensure_ascii=False, indent=1)
print("\nsalvato albo156_risultati.json")
