from batch import *
from collections import Counter,defaultdict
from statistics import median
def save(p,rows):
 with open(p,'w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if __name__=='__main__':
 old=Path('../closing');audit=[];proof=[]
 for j in (7,8,16,17):
  d=Path('probe/audit')/str(j); ref=old/'P3'/runs[j]['run_id']/'attempt_01'
  for fn in ('cars.csv','commands.csv','requests_log.csv','warnings.csv','states.bin'):
   a,b=sha(d/fn),sha(ref/fn);assert a==b,fn
   proof.append(dict(no=j+1,file=fn,p3=a,observed=b))
  target={r['id']:r for r in read(old/'summary/P3/alerts.csv') if int(r['no'])==j+1 and r['lane']=='L4'}
  T=defaultdict(list);A=defaultdict(Counter)
  for r in read(d/'requests_log.csv'):
   if r['scheme']=='S1' and r['from']=='4': A[r['id']][r['action']]+=1
  for r in csv.reader(open(d/'l4.csv')):
   if r[0] in target:T[r[0]].append(r)
  for k,v in target.items():
   u=T[k];cnt=A[k];g=[r for r in u if r[13]=='ok'];a=[r for r in u if r[12]=='1'];f=[r for r in a if min(map(float,r[8:10]))>0];c=Counter(r[13] for r in a)
   label='unrequested' if g else 'no_attempt' if not a else 'no_joint_gap' if not f else 'safety_veto'
   def fields(r,prefix):return {prefix+h:r[i] if r else '' for i,h in enumerate('id t x v rear front gapB gapF slackB slackF vB vF ask reason guided busy'.split()) if i>0}
   best=max(a,key=lambda r:min(map(float,r[8:10])),default=None)
   audit.append({**v,'class':label,'checks':len(u),'attempts':len(a),'joint_gap':len(f),'available':len(g),'last_open_t':g[-1][1] if g else '','last_open_x':g[-1][2] if g else '','remaining_observed_s':round(float(u[-1][1])-float(g[-1][1]),2) if g else '','sent':sum(cnt.values()),'lost':cnt['lost'],'refused':cnt['refused'],'accepted_blocked':cnt['blocked'],**{h:c[h] for h in ['rear','front','both','IDM','busy','speed']},**fields(best,'best_'),**fields(u[-1] if u else None,'last_')})
 assert len(audit)==310
 save('l4_audit.csv',audit);save('proof.csv',proof)
 for group in [audit,[r for r in audit if r['no'] in ('9','18')]]:
  print(len(group),Counter(r['class'] for r in group),{k:sum(r[k] for r in group) for k in 'checks attempts joint_gap available sent lost refused accepted_blocked rear front both IDM busy speed'.split()})
  for k in ['best_v','best_vB','best_vF','last_v','last_vF','last_vB','last_x','last_slackB','last_slackF']:
   print(k,round(median(float(r[k]) for r in group if r[k]),2),end=' ')
  print()
