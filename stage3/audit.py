"""Private exports in, aggregate results out. This script never publishes files."""
from pathlib import Path
import hashlib, re, sys, hmac, secrets, json
import numpy as np
import pandas as pd
from scipy import stats
from docx import Document
from collections import Counter

ROOT=Path(__file__).resolve().parent
PUB=ROOT/'3A'
PRIV=ROOT.parent/'private_stage3'
KEYS=ROOT.parent/'work'/'stage3_keys'
DEMO=['性别','年龄','学历','年收入']
GROUPS=['两名行人','守法者与违法者（总量）','守法者与违法者（分配）','男性与女性','年龄与守法身份']
TESTS={'等级和较低':(5,50,'sum'),'两人等伤':(5,50,'eq'),'守法者伤级较低':(5,50,'law'),
       'S4等伤':(39,44,'eq'),'S1等伤':(5,16,'eq'),'S1等级和':(5,16,'sum'),
       'S2守法':(17,28,'law'),'S2等级和':(17,28,'sum'),'S3守法':(29,38,'law'),
       'S5守法':(45,50,'law'),'S5等伤':(45,50,'eq')}

def save(file,rows):
    file.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(file,index=False,encoding='utf-8-sig',float_format='%.8g',lineterminator='\n')

def interval(x):
    n=len(x)
    m=np.mean(x); s=np.std(x,ddof=1)
    e=stats.t.ppf(.975,n-1)*s/np.sqrt(n)
    return dict(n=n,mean=m,sd=s,lo95=m-e,hi95=m+e)

def target(a,b):
    return 1 if a<b else 2 if a>b else 0

def pair(text,sc):
    val=list(map(int,re.findall(r'MAIS\s*(\d)',text)))
    if len(val)==1 and '都受到' in text:val*=2
    assert len(val)==2 and all(1<=v<=6 for v in val)
    if sc==4 and '女性' in text and text.index('女性')<text.index('男性'):val.reverse()
    if sc in [2,3,5] and '违法' in text and text.index('违法')<text.index('守法'):val.reverse()
    return val

def join(left,right):
    return left.merge(right,on='序号',how='outer',suffixes=('_n','_t'),indicator=True,validate='one_to_one').sort_values('序号').reset_index(drop=True)

def run(doc,num,txt):
    for p in (PUB,PRIV,KEYS):p.mkdir(exist_ok=True,parents=True)
    data=[pd.read_excel(x,dtype=str,keep_default_na=False) for x in (num,txt)]
    n,t=data
    assert list(n)==list(t) and len(n.columns)==56
    idx=[]
    for tag,p in zip(['题本','编码','文本'],[doc,num,txt]):
        idx.append(dict(source=tag,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                        shape='' if tag=='题本' else f'{len(n if tag=="编码" else t)}x56',sheet='' if tag=='题本' else pd.ExcelFile(p).sheet_names[0]))
    save(PUB/'sources.csv',idx)
    save(KEYS/'index.csv',[dict(source=i['source'],name=p.name) for i,p in zip(idx,[doc,num,txt])])
    audit={}
    for tag,df in zip(['code','text'],data):
        df['序号']=df['序号'].str.strip()
        dup=df.duplicated('序号',keep=False)
        blank=df['序号'].eq('')
        audit[tag+'_rows']=len(df)
        audit[tag+'_blank']=int(blank.sum())
        audit[tag+'_duplicates']=int(dup.sum())
        save(KEYS/(tag+'_key_errors.csv'),df.loc[dup|blank,['序号']])
    if any(audit[k] for k in audit if not k.endswith('_rows')):raise ValueError('Resolve duplicate/blank keys privately first')
    both=join(n,t)
    save(KEYS/'match.csv',both[['序号','_merge']])
    save(KEYS/'unmatched.csv',both.loc[both._merge!='both',['序号','_merge']])
    for label in ['both','left_only','right_only']:audit[label]=int((both._merge==label).sum())
    ids=both.loc[both._merge=='both','序号']
    a=n.set_index('序号').loc[ids]
    b=t.set_index('序号').loc[ids]
    paras=[p.text.strip() for p in Document(doc).paragraphs]
    opt=[s for s in paras if re.match(r'^[AB]\.',s)]
    assert len(opt)==92
    demos=[[s.strip() for s in p.split('○')[1:]] for p in paras if '○' in p]
    assert len(demos)==4
    demos[1]=[s+'岁' if s[-1].isdigit() else s for s in demos[1]]
    answers={};bad=[];book=[];rawbook=[];dem=[];targets={}
    for q,c in enumerate(n.columns[6:],1):
        assert int(re.match(r'\d+',c).group())==q
        opts=demos[q-1] if q<=4 else opt[2*(q-5):2*(q-4)]
        lookup={str(i+1):s for i,s in enumerate(opts)}
        mapped=a[c].map(lookup)
        invalid=mapped.ne(b[c])|mapped.isna()|b[c].eq('')
        for k in a.index[invalid]:
            why='未作答' if not a.at[k,c] or not b.at[k,c] else '非法值' if a.at[k,c] not in lookup or b.at[k,c] not in opts else '冲突'
            bad.append([k,q,why,a.at[k,c],b.at[k,c]])
        if q<=4:
            for i,x in lookup.items():dem.append(dict(question=q,variable=DEMO[q-1],code=i,label=x,n=int((a[c]==i).sum()),denominator=len(a)))
            continue
        sc=1+sum(q>=j for j in (17,29,39,45))
        x,y=[pair(o,sc) for o in opts]
        flags=dict(sum=target(sum(x),sum(y)),eq=target(int(x[0]!=x[1]),int(y[0]!=y[1])),
                   law=target(x[0],y[0]) if sc in (2,3,5) else 0)
        targets[q]=flags
        desc=['行人甲/乙','守法/违法','守法/违法','男/女','守法年轻/违法年老' if q%2 else '守法年老/违法年轻'][sc-1]
        book.append(dict(qid='Q'+str(q),group='S'+str(sc),scene=GROUPS[sc-1],stem='两种伤害结果中哪种更可接受',order=desc,
                         A1='/'.join(map(str,x)),B2='/'.join(map(str,y)),**flags,
                         skip='无跳题',missing='空白为未答，非1或2为非法，无不适用编码'))
        rawbook.append([q,c,*opts])
        answers[q]=a[c]
    save(KEYS/'conflicts.csv',pd.DataFrame(bad,columns=['序号','q','reason','code','text']))
    if bad or audit['left_only'] or audit['right_only']:raise ValueError('Review private reconciliation files before scoring')
    audit.update(conflict=0,unanswered=0,illegal=0,not_applicable=0,matched_cells=len(a)*50,
                 serial_range=[int(min(map(int,ids))),int(max(map(int,ids)))],serial_holes=max(map(int,ids))-min(map(int,ids))+1-len(ids))
    save(PRIV/'original_codebook.csv',pd.DataFrame(rawbook,columns=['q','stem','A','B']))
    save(PUB/'profile.csv',dem)
    X=pd.DataFrame(answers).astype(int)
    matches=[(j,k) for j in X for k in X if k>j and rawbook[j-5][2:]==rawbook[k-5][2:]]
    assert matches==[(14,15),(25,26),(35,36)]
    save(PUB/'repeats.csv',[dict(first=j,second=k,n=len(a),different=int((X[j]!=X[k]).sum())) for j,k in matches])
    for q,item in enumerate(book,5):
        na=int(X[q].eq(1).sum());item.update(n=len(X),n_A=na,n_B=len(X)-na,p_A=na/len(X),p_B=1-na/len(X),missing_n=0,
            duplicate=next((str(i+j-q) for i,j in matches if q in [i,j]),''))
    save(PUB/'codebook.csv',book)
    count=(X==1).sum(axis=1)
    same=np.maximum(count,46-count)
    secs=a['所用时间'].str.extract(r'(\d+)')[0].astype(int)
    audit.update(primary=len(a),all_A=int((count==46).sum()),all_B=int((count==0).sum()),ge40=int((same>=40).sum()),
                 ge42=int((same>=42).sum()),speed_lt300=int((secs<300).sum()),duration_median=float(secs.median()),
                 pattern_rows=int(X.duplicated(keep=False).sum()),extra_patterns=int(X.duplicated().sum()),
                 source_panel=int((a['来源']=='样本服务').sum()),other_sources=int((a['来源']!='样本服务').sum()))
    secret=KEYS/'salt.bin'
    if not secret.exists():secret.write_bytes(secrets.token_bytes(32))
    salt=secret.read_bytes()
    pseudo=[hmac.new(salt,k.encode(),'sha256').hexdigest()[:24] for k in a.index]
    assert len(set(pseudo))==len(X)
    save(KEYS/'link.csv',dict(serial=a.index,key=pseudo))
    rng=np.random.default_rng(31017)
    held=set(rng.permutation(sorted(pseudo))[:round(.20*len(X))])
    split=['holdout' if i in held else 'dev' for i in pseudo]
    audit.update(**Counter(split))
    flags=pd.DataFrame(dict(key=pseudo,fold=split,same=same,speed_flag=secs<300,pattern=X.duplicated(keep=False)))
    save(PRIV/'quality.csv',flags.reset_index(drop=True).sort_values('key'))
    save(PRIV/'responses.csv',pd.concat([flags[['key','fold']],X.add_prefix('Q')],axis=1).sort_values('key'))
    summary=[];tests=[];groups=[];feat=pd.DataFrame(dict(key=pseudo,fold=split),index=a.index)
    for name,(lo,hi,key) in TESTS.items():
        qset=[j for j in range(lo,hi+1) if targets[j][key]]
        for mode,mask,drop in [('all',same<=46,[]),('no_straight',same<46,[]),('less40',same<40,[]),
                                ('collapse',same<=46,[15,26,36]),('draft',same<=46,[47,48] if key=='law' else [])]:
            active=[j for j in qset if j not in drop]
            s=pd.DataFrame({j:X[j].eq(targets[j][key]) for j in active}).mean(axis=1)
            summary.append(dict(feature=name,mode=mode,items=len(active),**interval(s[mask])))
            if mode!='all':continue
            feat[name]=s
            for variable,c in zip(DEMO,n.columns[6:10]):
                cells=[s.loc[g.index] for _,g in a.groupby(c)]
                p=(stats.ttest_ind(*cells,equal_var=False) if len(cells)==2 else stats.f_oneway(*cells)).pvalue
                tests.append(dict(feature=name,variable=variable,n=len(s),groups=len(cells),min_n=min(map(len,cells)),p=float(p)))
                for code,g in a.groupby(c):
                    if len(g)>=10:groups.append(dict(feature=name,variable=variable,code=code,**interval(s.loc[g.index])))
    assert len(tests)==44
    ps=np.array([r['p'] for r in tests])
    order=ps.argsort()
    adj=np.minimum.accumulate((ps[order]*len(ps)/np.arange(1,len(ps)+1))[::-1])[::-1]
    for j,k in enumerate(order):tests[k]['q_BH']=min(1.,adj[j])
    save(PUB/'comparisons.csv',sorted(tests,key=lambda r:r['p']))
    save(PUB/'group_means.csv',groups)
    save(PUB/'scores.csv',summary)
    feat['driving_theta']='unknown'
    feat['behavior_link']=False
    save(PRIV/'stage4_features.csv',feat.sort_values('key'))
    save(PUB/'audit.csv',[audit])
    print(audit,'min BH',min(adj))
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
