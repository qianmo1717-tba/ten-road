from diagnose21 import *
def compile_reject():
 s=Path('DCTRL.cs').read_text()
 s=s.replace('Choice winner=null;', 'int all=0,stopok=0,geomok=0,frontok=0,rearok=0,both=0;Choice winner=null;')
 s=s.replace('if(x+speed*speed/6+3>202&&a.x<185)continue;','all++;if(x+speed*speed/6+3>202&&a.x<185)continue;stopok++;',1)
 s=s.replace('Choice item=new Choice','''if(xm>=a.len&&xm+3.2*speed+10<=230&&speed>=1.6){geomok++;if(g1>0)frontok++;if(g2>0)rearok++;if(ok)both++;}
     Choice item=new Choice''')
 s=s.replace('bool late=ms>200;', '''if(fit==0)empty.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7},{8}",now,a.id,a.x,all,stopok,geomok,frontok,rearok,both);
  bool late=ms>200;''',1)
 s=s.replace('static StreamWriter tr;','static StreamWriter tr,empty;').replace('tr=new StreamWriter("gap.csv");','empty=new StreamWriter("empty.csv");empty.WriteLine("t,id,x,all,stop,geometry,front,rear,both");tr=new StreamWriter("gap.csv");').replace('tr.Close();','tr.Close();empty.Close();')
 assert s.count('empty.WriteLine')==2
 build('DReject',s)
def probe_case(u):
 d=Path('reject')/u
 if not d.exists():execute('DReject',d,plan[u],3000,to.get(u))
 v=digest(d/'states.bin');assert v==manifest[u]['sha256'],u
 rows=read(d/'empty.csv');assert len(rows)==int(orig[u]['no_fit'])
 print(u,len(rows),flush=True)
 return rows,v
if __name__=='__main__':
 compile_reject();a=[];h=[]
 old={(x['run_id'],x['t'],x['id']) for x in read(out/'initial_empty.csv')}
 for u in sorted(orig):
  if not u.startswith('CTRL') or u.endswith('TREE'):continue
  rows,v=probe_case(u)
  h.append(dict(run_id=u,sha256=v,match=1,empty=len(rows)))
  for x in rows:
   assert int(x['both'])==0 and (u,x['t'],x['id']) in old
   reason='stopping' if x['stop']=='0' else 'geometry_speed' if x['geometry']=='0' else 'both_fail' if x['front']==x['rear']=='0' else 'front' if x['front']=='0' else 'rear' if x['rear']=='0' else 'disjoint'
   a.append(dict(run_id=u,**x,reason=reason))
 assert len(a)==len(old)
 print(Counter(x['reason'] for x in a))
 save(out/'empty_reasons.csv',a);save(out/'empty_match.csv',h)

