from scan import *
from audit import frames
cases=[('normal3000_N_51101',68.8,'R0006'),('normal3000_N_51103',228,'R0027'),('high4000_N_51101',332.8,'R0041'),('high4000_N_51101',551,'R0070'),('stress5400_N_51109',604.8,'R0035'),('stress5400_N_51109',607,'R0065')]
data=[];blank=[];refs=[];detail=[]
for key in sorted(set(i[0] for i in cases)):
 d=src/'V5_20seeds'/key
 ty={r['id']:r['type'] for r in read(d/'demand.csv')}
 old={(r['ego'],float(r['t'])):r for r in read(P('runs')/key/'interaction.csv')}
 foci={(round(t+.2*j,1),ego) for k,t,ego in cases if k==key for j in range(-2,3)}
 times={t:ego for t,ego in foci}
 for t,cars in frames(d,270,ty):
  if t>max(times):break
  if key.startswith('stress') and 267<=t<=607:
   a=next((v for v in cars if v.id=='R0035'),None)
   if a:detail.append(dict(t=t,s=a.s,y=a.y,ms=a.speed,accel=a.a,lane=a.lane,occupied='+'.join(map(str,a.occ))))
  if t not in times:continue
  ego=times[t]
  for v in cars:
   data.append(dict(case=key,t=t,ego=ego,id=v.id,type=ty[v.id],s=round(v.s,3),y=v.y,length=v.length,width=v.width,lane=v.lane,speed=v.speed,acceleration=v.a))
  refs.append(dict(case=key,**old[ego,t]))
  blank.append(dict(case=key,t=t,ego=ego,**{x:'' for x in 'head occupied front rear gapF gapR adjF adjR competitors event reviewer firstError reason retest'.split()}))
assert len(blank)==30
save('片段_原始位置',data);save('片段_盲核表',blank);save('片段_算法输出',refs);save('货车R0035轨迹',detail)
print('sample',len(data),len(detail))
print('handover',refs[-4:])
for r in refs:
 if r['t'] in ('604.8','68.8','228.0'):print(r)
