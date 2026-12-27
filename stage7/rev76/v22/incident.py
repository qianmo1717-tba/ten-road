from common import *
import mmap,struct
def review():
 d=Path('buffer/5400_1761010_UNIF_near');b=Path('raw/5400_1761010_UNIF/near')
 event=read(d/'rollback.csv')[0];stat=read(d/'stat.csv')[0];audit=read(d/'extra.csv')[0]
 car=next(x for x in read(d/'cars.csv') if x['id']==event['id'])
 idx=int(car['index']);t0=round(10*float(event['t']));end=round(10*float(car['merge']))
 assert end>t0 and stat['timeout']=='1'
 assert (d/'remove.txt').read_bytes()==(b/'remove.txt').read_bytes()
 assert (d/'response.txt').read_bytes().startswith((b/'response.txt').read_bytes())
 trace=[];a=0;rows=[];first=None
 with (b/'states.bin').open('rb') as bf,(d/'states.bin').open('rb') as df,mmap.mmap(bf.fileno(),0,access=mmap.ACCESS_READ) as base,mmap.mmap(df.fileno(),0,access=mmap.ACCESS_READ) as bad:
  pos=0;other=0;v0=None
  for k in range(1,end+1):
   n1=struct.unpack_from('<i',base,pos)[0];n2=struct.unpack_from('<i',bad,other)[0]
   if first is None and base[pos:pos+4+17*n1]!=bad[other:other+4+17*n2]:first=k
   if k>=t0:
    rb=next(y for y in struct.iter_unpack('<ifffB',base[pos+4:pos+4+17*n1]) if y[0]==idx)
    rd=next(y for y in struct.iter_unpack('<ifffB',bad[other+4:other+4+17*n2]) if y[0]==idx)
    rows.append(dict(t=k/10,id=event['id'],x_ref=rb[1],x_fail=rd[1],speed_ref=rb[3],speed_fail=rd[3],a_fail=(rd[3]-v0)*10 if v0 is not None else ''));v0=rd[3]
   pos+=4+n1*17;other+=4+n2*17
 assert first==t0+1,first
 data=dict(study_id=d.name,**event,first_different=first/10,a1=rows[1]['a_fail'],a2=rows[2]['a_fail'],merge=car['merge'],scan_margin=audit['min_margin'],risks=sum(float(audit[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames max_stop_s'.split()),rejected=1)
 save(out/'timeout_case.csv',[data]);save(out/'timeout_trace.csv',rows);print(data)
 save(out/'attempt_files.csv',[dict(path=f.as_posix(),bytes=f.stat().st_size,sha256=sha(f)) for f in d.glob('*') if f.is_file()])
if __name__=='__main__':review()

