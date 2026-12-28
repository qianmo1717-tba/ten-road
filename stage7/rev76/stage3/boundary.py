"""Post hoc: exact shared-posterior test against 46 pure types at the recorded state."""
from replay import *
import ast
def compute(root,folder):
    out=[]
    for group in ('HOMO','BIMODAL','UNIF'):
        d=load(root,'4000_1761001_'+group)
        with gzip.open(folder/(group+'_calls.csv.gz'),'rt') as fp:
            for x in csv.DictReader(fp):
                if x['possible']!='1':continue
                t,r,f=int(x['tick']),x['R'],x['F']
                details={j:(delta,p2) for j,delta,p2,p3,p4 in ast.literal_eval(x['slot0'])}
                win=ast.literal_eval(x['logged'])
                curves={}
                for c in d['opts'][t,r]:
                    if c['feasible']!='1':continue
                    s,j=int(c['slot']),int(c['step'])
                    base=float(c['cost'])
                    if s==0 and f and d['kind'][f][0]=='H':
                        delta,p=details[j]
                        curves[s,j]=[base+(v-p)*delta for v in response(d,t,r,f,j)]
                    else:curves[s,j]=[base]*46
                margin,deg,alt=min((v-curves[win][k],k,other) for other,vals in curves.items()
                                  if other!=win for k,v in enumerate(vals))
                a=d['states'][t,r]
                g=d['gaps'][t,r]
                lead=d['states'].get((t,g['lead']))
                acc=(a[1]-d['states'][t-1,r][1])*10
                def cmd(pair):return command(a,lead,acc,pair[1],float(x['logged_ms']))
                before,after=cmd(win),cmd(alt)
                reachable=[min(curves,key=lambda z:curves[z][k]) for k in grid]
                out.append(dict(x=a[0],v=a[1],cap_win=before[0],cap_alt=after[0],bias_win=before[1],
                                bias_alt=after[1],cmd_win=before[2],cmd_alt=after[2],
                                pure_type_command_change=int(any(abs(cmd(z)[2]-before[2])>1e-6 for z in reachable)),group=group,tick=t,R=r,F=f,updates=x['updates'],winner=win,alt=alt,
                                minimum_margin=margin,angle=deg,classification='switch' if margin<-.0002 else
                                'stable' if margin>.0002 else 'uncertain',p2=x['p2'],p3=x['p3']))
    with (folder/'boundary.csv').open('w',newline='',encoding='utf8') as fp:
        w=csv.DictWriter(fp,fieldnames=list(out[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    print(Counter((x['classification'],int(x['updates'])>0) for x in out))
    print(Counter((x['R'],x['F']) for x in out if int(x['updates'])>0))
if __name__=='__main__':compute(Path(sys.argv[1]),Path(sys.argv[2]))
