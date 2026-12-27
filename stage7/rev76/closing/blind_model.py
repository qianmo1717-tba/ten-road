from pathlib import Path
import csv
s=Path('posterior.py').read_text(encoding='utf8')
s=s.replace('def replay(j,seed):','records=[]\ndef replay(j,seed):').replace('  if who in hist:',"  matched_time=-1;donor=-1\n  if who in hist:",1).replace('    don=hist[F[match]];', '    matched_time=T[match]+10;donor=F[match];assert donor!=who and matched_time<=T[i];don=hist[F[match]];')
s=s.replace('  if who not in hist:assert', '''  if seed==11:
   q=outputs[-1];lbl='constrained' if forced[i] else 'KYLA'[y[i]]
   for wait in [4.,4.5]:
    records.append([j,i,who,T[i],lbl,donor,matched_time,wait,0,*[int(9-7*v<wait) for v in q],*q])
  if who not in hist:assert''')
s=s.replace("with open('posterior.csv'","with open('blind_posterior.csv'")
exec(s)
with open('matched.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('period idx F t observed donor evidence_end wait passive C1 C2 C3 C4 p1 p2 p3 p4'.split());w.writerows(records)
assert len(records)==4462
for wait in [4,4.5]:
 a=[r for r in records if r[7]==wait]
 print(wait,len(a),sum(x[10]!=x[11] for x in a),sum(x[11]!=x[12] for x in a),sum(x[5]!=-1 for x in a))

