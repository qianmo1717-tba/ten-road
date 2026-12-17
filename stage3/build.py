"""Recreate all public 3B–3E outputs from the existing Git checkout."""
import csv, json, sys, hashlib, zipfile, statistics, math
from dataclasses import asdict,replace
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from response import ACTIONS, State, Approach, evaluate, design, population

P=Path(__file__).resolve().parent
BASE=P.parent
SEED=31217

def table(name,rows):
    path=P/name
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)

def save(name,x):
    (P/name).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')

def survey():
    bank=[];rows=[]
    for key,block,s in design():
        r=evaluate(s)
        bank.append(dict(id=key,block=block,s=asdict(s),modes=r['modes'],own=r['own'],other=r['other']))
        row=dict(id=key,block=block,**asdict(s),modes=r['modes'],informative=int(r['informative']))
        for b in ACTIONS:
            row[b+'_self']=r['own'][b] if b in r['modes'] else ''
            row[b+'_wait']=r['other'][b] if b in r['modes'] else ''
            row[b+'_blocked']='|'.join(r['why'][b])
        rows.append(row)
    table('3B/cards.csv',rows)
    html=(P/'form.template').read_text(encoding='utf8').replace('__BANK__',json.dumps(bank,ensure_ascii=False,separators=(',',':')))
    (P/'3B/pilot.html').write_text(html,encoding='utf8',newline='\n')

FIELDS={
'length':('物理','车长','m','>0'),'width':('物理','车宽','m','0–3.75 开区间'),
'maxSpeed':('物理','最高速度','m/s','>0，另受限速约束'),'accel':('物理','加速能力','m/s²','>0'),
'decel':('风格','常规制动设置','m/s²','正值，≤紧急能力'),'emergencyDecel':('物理','紧急制动能力','m/s²','≥常规制动'),
'minGap':('风格','最小停车间隙','m','≥0'),'tau':('风格','期望时距','s','>0，不代替反应时间'),
'speedFactor':('风格','限速乘数','1','>0，受最高速度截断'),'speedDev':('风格','速度因子离散度','1','≥0'),
'sigma':('风格','Krauss 扰动','1','[0,1]，CH 未显式设置'),
'carFollowModel':('跟驰','跟驰规则','类别','按原模型读取'),'actionStepLength':('更新','决策更新间隔','s','0.2 的正整数倍'),
'laneChangeModel':('换道','换道规则','类别','按原模型读取'),'lcCooperative':('换道','协作系数','1','当前值 1'),
'lcSpeedGain':('换道','速度收益系数','1','当前值 1'),'lcKeepRight':('换道','主动靠右倾向','1','主线 0，匝道 0.6')}

def parameters():
    rows=[]
    with zipfile.ZipFile(BASE/'V5/baseline.zip') as z:
        src=ET.fromstring(z.read('04_运行配置与摘要/normal3000_N_51101/flow.rou.xml'))
    types={}
    for origin in 'MR':
        for node in src.findall('vType'):
            tag=node.get('id')
            vid=origin+'_'+tag
            p=dict(node.attrib,id=vid)
            if origin=='M':p['lcKeepRight']='0'
            if vid=='R_TH':p['actionStepLength']='0.2'
            types[vid]=p
            for field,(layer,meaning,unit,constraint) in FIELDS.items():
                if tag.endswith('A') and layer!='物理':layer='AV策略'
                value=p.get(field,'未指定')
                rows.append(dict(type=vid,layer=layer,parameter=field,meaning=meaning,value=value,unit=unit,
                     distribution='固定输入' if value!='未指定' else '不插补',constraint=constraint,
                     source='外部设定',evidence='6cc4e7d · V5.3 step / study/v53.py, candidate.py, V5/baseline.zip',
                     field_validated='否',limit='模型配置，非现场测量'))
    table('3C/types.csv',rows)
    save('3C/v53_types.json',types)
    runs=list(csv.DictReader((BASE/'results/v53/runs.csv').open(encoding='utf-8-sig')))
    runs=[r for r in runs if r['batch']=='new' and r['arm']=='step']
    assert len(runs)==60
    summary=[]
    for r in runs:
        d=BASE/'work/v53_step'/r['case']/'flow.rou.xml'
        if d.exists():
            assert hashlib.sha256(d.read_bytes()).hexdigest()==r['inputSHA256']
            assert {v.get('id'):v.attrib for v in ET.parse(d).findall('vType') if '_' in v.get('id')}==types
        summary.append({k:r[k] for k in ['case','inputSHA256','slow10','static','slide','slope','collisions','unfinished','warnings']})
    table('3C/background.csv',summary)
    print('verified local flow files',sum((BASE/'work/v53_step'/r['case']/'flow.rou.xml').exists() for r in runs))

def examples():
    base=State()
    out=[];detail=[]
    for name,s,u,t,lam,style,scale in [
      ('no_svo',base,Approach(),0,3,0,10),
      ('anchor',base,Approach(),30,3,0,10),
      ('preference',base,Approach(),60,3,0,10),
      ('style',base,Approach(),30,3,1.5,10),
      ('blocked_rear',replace(base,back=22),Approach(),30,3,0,10),
      ('forced_brake',replace(base,front=24,lead_a=-1),Approach(),30,3,0,10),
      ('open',replace(base,adjacent=True,front=46),Approach(),30,3,0,10),
      ('cut',replace(base,adjacent=True,front=46,cut=True),Approach(),30,3,0,10),
      ('late',base,Approach('late',8,2.5,0),30,3,0,10),
      ('fast',replace(base,remaining=63),Approach('fast',8,4.5,3),30,3,0,10),
      ('speed_ref',replace(base,remaining=63),Approach(),30,3,0,10),
      ('failed',replace(base,front=24,lead_a=-1,back=22),Approach(),30,3,0,10),
      ('scale_equivalent',base,Approach(),30,6,0,20),
      ('less_random',base,Approach(),30,6,0,10)]:
        r=evaluate(s,u,t,lam,style,scale)
        out.append(dict(example=name,theta=t,lam=lam,style=style,scale=scale,modes=r['modes'],status=r['state'],
                        **{b:round(r['prob'][b],6) for b in ACTIONS},**{'block_'+b:'|'.join(r['why'][b]) for b in ACTIONS}))
        detail.append(dict(example=name,s=asdict(s),u=asdict(u),theta=t,lam=lam,style=style,scale=scale,result=r))
    table('3D/examples.csv',out)
    save('3D/requests.json',detail)
    save('3D/priors.json',dict(default='no_svo',no_svo={'theta':0,'lambda':3},
        frozen_sensitivity={'theta_degrees':[0,30,60],'weights':[1/3]*3,'lambda':3,'C2_prob':population(base)},
        questionnaire_prior=None,individual_theta=None,behavior_link=False))

def recovery():
    g=np.random.default_rng(SEED)
    X=np.array([[-s.cost/10,s.benefit/10] for i,b,s in design() if i.startswith('C')])
    assert np.linalg.matrix_rank(X)==2
    records=[];summary=[]
    for t,lam in [(0,3),(30,3),(60,3),(30,.6),(30,6)]:
        true=np.array([math.cos(math.radians(t)),math.sin(math.radians(t))])*lam
        p=expit(X@true)
        # Independent groups of 250 artificial respondents per Monte Carlo experiment.
        trials=[]
        for rep in range(100):
            obs=(g.random((250,4))<p).astype(int)
            y=obs[:200].sum(axis=0)
            def loss(z):
                v=X@z
                return (200*np.logaddexp(0,v)-y*v).sum(),X.T@(200*expit(v)-y)
            fit=minimize(loss,[1.,0.],jac=True,method='BFGS',options={'gtol':1e-6})
            if not fit.success and np.linalg.norm(fit.jac)>1e-4:raise ValueError(fit.message)
            theta=math.degrees(math.atan2(fit.x[1],fit.x[0]))
            l=float(np.linalg.norm(fit.x))
            pred=expit(X@fit.x)
            test=obs[200:]
            def nll(probs):
                return -float(np.mean(test*np.log(probs)+(1-test)*np.log1p(-probs)))
            # Matched no-SVO baseline estimates the inverse temperature on development data.
            null=minimize(lambda a:loss([float(a[0]),0])[0],[1.],bounds=[(0,20)])
            assert null.success
            trials.append(dict(theta=t,lam=lam,rep=rep+1,estimate=theta,lambda_hat=l,
                     outside=int(not(-30<=theta<=75 and 0<l<=20)),test_nll=nll(pred),
                     null_nll=nll(expit(X[:,0]*null.x[0])),test_brier=float(np.mean((test-pred)**2))))
        records.extend(trials)
        def avg(k):return statistics.mean(x[k] for x in trials)
        v=np.array([x['estimate'] for x in trials])
        summary.append(dict(theta=t,lam=lam,reps=len(v),dev=200,holdout=50,mean_theta=v.mean(),mae=np.abs(v-t).mean(),
          p025=np.quantile(v,.025),p975=np.quantile(v,.975),outside=sum(x['outside'] for x in trials),
          mean_lam=avg('lambda_hat'),mae_lam=statistics.mean(abs(x['lambda_hat']-lam) for x in trials),
          nll=avg('test_nll'),null_nll=avg('null_nll'),brier=avg('test_brier')))
    table('3E/recovery.csv',summary)
    table('3E/replications.csv',records)
    bad=np.array([[-.2,.3],[-.4,.6]])
    save('3E/identification.json',dict(seed=SEED,full_rank=int(np.linalg.matrix_rank(X)),full_X=X.tolist(),
         condition_number=float(np.linalg.cond(X)),bad_X=bad.tolist(),bad_rank=int(np.linalg.matrix_rank(bad)),
         collinear_predictions=[expit(bad@b).tolist() for b in ([1,1],[2.5,2])]))

if __name__=='__main__':
    survey();parameters();examples();recovery()
