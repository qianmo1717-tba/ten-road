from audit import *
import summarize as s
def compare(key):
 s.runs=blocks[key]
 old=s.read
 def adapter(p):
  p=Path(p)
  if p.name=='sweep.csv':p=p.with_name('extra.csv')
  if p.name=='nose.csv':p=p.with_name('extra_nose.csv')
  return old(p)
 s.read=adapter
 s.summarize('raw','.',{'ORG':'step','CTRL':'CTRL','L3':'L3'}[s.runs[0]['batch']]+'.cs')
 s.read=old
 for a,b in zip(read('summary/raw/results.csv'),read('raw/'+key+'.csv'),strict=True):
  for k in a:
   if k in ['sum_delay_s','sum_capped_s']:assert abs(float(a[k])-float(b[k]))<.00006
   else:assert a[k]==str(b[k]),(k,a[k],b[k])
 print('MATCH',key)
 Path('summary/raw').rename('summary/'+key)
if __name__=='__main__':
 for k in sys.argv[1:]:compare(k)

