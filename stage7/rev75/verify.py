"""Rebuild public numerical checks and fail closed on the development set."""
from pathlib import Path
import csv,json,zipfile,io,hashlib,sys
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
T=D.parent/'rev73'
C=D.parent/'rev74'
def diff(x):
    z=np.asarray(x,float)
    rng=np.random.default_rng(737475)
    q=np.percentile(rng.choice(z,(5000,len(z))).mean(axis=1),[2.5,97.5])
    return dict(n=len(z),plus=int((z>0).sum()),minus=int((z<0).sum()),mean=float(z.mean()),interval=q.tolist())

def rebuild():
    a=pd.read_csv(T/'rolling.zip')
    assert not a.duplicated(['seed','stress','arm']).any()
    g=a.set_index(['arm','stress','seed']).sort_index()
    x,y=g.loc['online'],g.loc['gate']
    cols=['act','obs','updates','status','merged','hit','brake']
    assert len(a)==512*13 and len(x)==2560 and x[cols].equals(y[cols])
    assert (x.scans==y.scans+y.skipped).all()
    z=x.loc['base']
    assert (z.act==g.loc['fixed'].loc['base'].act).all()
    assert z.act.equals(g.loc['shuffle'].loc['base'].act)
    i=pd.read_csv(T/'identity.zip').set_index(['arm','seed']).sort_index()
    assert len(i)==2048 and not i.loc['gate'].different.any()
    switches=i.loc['online'].targets.map(lambda s:len(set(s.split('/')))>1)
    ext=json.loads((T/'transfer.json').read_text())
    obs=[r for k,r in ext.items() if k.startswith('trajectories')]
    n=sum(r['scored_tracks'] for r in obs)
    assert len(obs)==3 and np.allclose(sum(np.array(r['scores'])*r['scored_tracks'] for r in obs)/n,ext['pooled'])
    old=pd.read_csv(C/'revisit.zip')
    assert len(old)==256 and sum(old.joint>0)==109
    tree=pd.read_csv(C/'tree.zip')
    assert len(tree)==8192 and not tree[['hit','ego','unresolved']].values.any()
    compare={}
    for k,t in tree.groupby(['budget','mode','seed']):
        assert t['first'].nunique()==1 and t.groupby('signal')['next'].nunique().max()==1
    for b,t in tree.groupby('budget'):
        nominal=t[((t.signal==0)&(t.elapsed==-1))|((t.signal==1)&(t.elapsed>0))]
        both=nominal.groupby(['seed','mode'])['merge'].min().unstack()
        miss=t[t.signal==0].groupby(['seed','mode'])['merge'].min().unstack()
        compare[str(b)]=dict(joint=both.sum().to_dict(),miss=miss.sum().to_dict(),
             tree_equal=diff(both.tree-both.equal),miss_equal=diff(miss.tree-miss.equal),equal_cv=diff(both.equal-both.cv))
    ch=pd.read_csv(C/'channels.csv')
    e=pd.read_csv(C/'windows.zip')
    ins=pd.read_csv(C/'insertion.csv')
    b=pd.read_csv(C/'boundary.csv')
    assert b.equals(ins[b.columns])
    assert len(ch)==len(b)==24 and len(e)==ch.dynamic.sum()+ch.static.sum()
    assert (ins.dynamic==ins.new_body+ins.already+ins.unseen).all()
    assert (e.from_tick==e.start-15).all() and (e.to_tick==e.end+15).all()
    assert ch.groupby(['q','seed']).inputs.nunique().eq(1).all()
    assert not ch[ch.arm=='SPEED'].lane.sum() and not ch[ch.arm=='LANE'].speed.sum()
    grid=pd.read_csv(D/'grid.csv')
    receipts=pd.read_csv(D/'receipts.csv')
    assert len(receipts)==24 and receipts.cycles.sum()==180000
    assert len(grid)==36 and grid.groupby(['q','seed']).mb.nunique().eq(1).all()
    runs=grid.set_index(['arm','seed','q']).sort_index()
    a=runs.loc['CV71']; h=runs.loc['NORAMP']; p=runs.loc['POST71']
    assert a.inputs.equals(p.inputs)
    slope=a.groupby(level=0).flow.diff()/250
    feasible=(slope<.5)&(a.share>=.1)&(h.share<.1)&(a.pending<=a.n*.05)&(h.pending<=h.n*.01)
    screen=pd.read_csv(D/'screen.csv').set_index(['seed','q']).sort_index()
    assert np.allclose(slope.dropna(),screen.slope) and feasible[slope.notna()].eq(screen.passed).all()
    screen_ok=screen.groupby(level=1).passed.sum().eq(3)
    safe=not bool(pd.concat([a,p])[['dynamic','static','collisions','overlap','min_risk','timeouts']].sum().sum())
    return dict(phase='development',online_geo=diff(z.merged-g.loc['geo'].loc['base'].merged),
        online_fixed=diff(z.merged-g.loc['fixed'].loc['base'].merged),switches=int(switches.sum()),
        external_tracks=n,branch=compare,screen_candidates=screen_ok[screen_ok].index.tolist(),
        safety_pass=safe,formal_implementations_verified=False,locked_demand=None,
        confirmation_seeds=[],joint_pass=False,stage8_started=False)

if __name__=='__main__':
    output=json.dumps(rebuild(),indent=2)+'\n'
    path=D/'decision.json'
    if sys.argv[1:]==['--init']:
        with path.open('x') as f:f.write(output)
    else:
        assert output==path.read_text()
        for line in (D/'SHA256.txt').read_text().splitlines():
            h,name=line.split()
            assert hashlib.sha256((D.parent/name).read_bytes()).hexdigest()==h,name
        print('Development evidence verified. Formal confirmation remains closed.')
