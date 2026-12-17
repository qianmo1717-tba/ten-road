"""Compare the same ramp demand IDs across arms, keeping new and persistent failures."""
from measure import *

def build():
    out=ROOT/'results/trials'
    groups=[]; changes=[];pilot=[]
    data={}
    for a in ['base','joint','space']:
        data[a]={(k,r['id']):r for k in CASES for r in read(WORK/'metrics'/a/k/'events.csv')}
        assert data[a].keys()==data['base'].keys() and len(data[a])==5760
        for typ in ['all','CH','CA','TH','TA']:
            g=[r for r in data[a].values() if typ=='all' or r['type']==typ]
            stc=[r for r in g if r['static']=='1']
            groups.append(dict(arm=a,type=typ,n=len(g),static=len(stc),
                firstAtEnd=sum(float(r['firstPos'])>=269.99 for r in stc),
                both=sum(r['slow10']=='1' for r in stc),slow10=sum(r['slow10']=='1' for r in g),
                rejected=sum(r['status']=='reject' for r in g),peak_s=max(float(r['peakSlow_s']) for r in g)))
        if a!='base':
            for metric in ['static','slow10']:
                counts=collections.Counter((data['base'][k][metric],v[metric]) for k,v in data[a].items())
                changes.append(dict(arm=a,metric=metric,neither=counts['0','0'],resolved=counts['1','0'],
                                    new=counts['0','1'],persistent=counts['1','1']))
    write(out/'types.csv',groups)
    write(out/'transitions.csv',changes)
    for a in ['early','bound']:
        for key in ['stress5400_N_51109','high4000_N_51101','normal3000_N_51101','stress5400_N_51101']:
            measure((a,key))
            pilot+=read(WORK/'metrics'/a/key/'run.csv')
    write(out/'pilot.csv',pilot)

if __name__=='__main__':build()
