"""Frozen development protocol. No confirmation seed allocation."""
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OLD=HERE.parent/'rev61'
sys.path.insert(0,str(OLD))
SEEDS=(61101,61102)
DEMAND=('normal3000','high4000','stress5400')
ARMS=('DET62','MIX62','NO_PRE62','DET0')
COMMON=dict(version='6.2',scope='development',B_role=None,is_reference_only=False,
    background='V5.3 step / 6.1 two carriageways',heterogeneity='V5.3 eight source types',
    authority='partial / auto R / head speed+lane request / second speed / SUMO safety and lateral',
    admission='native',activation_m=-100,pre_bounds=[-3.5,1.],supply='V5 fixed',
    safety='6.1 MPC + mean feedback + low speed guard 6.2',compute_budget_ms=200,
    gap_selection='dynamic',candidate_offsets=[-1.,0.,1.],period_s=.2,
    information_set='measured local state, observed history, vehicle type, no future or driver truth',
    warning=True,pre=True,active_approach=True,seed_policy='old development only')
POLICIES={a:dict(COMMON,policy_id=a,display_name=a,pre=a in ('MIX62','DET62'),
            prediction_model='deterministic' if a.startswith('DET') else '4.1 KYLA',
            svo_mode='none' if a.startswith('DET') else 'three-angle posterior',
            svo_update='none' if a.startswith('DET') else 'online',
            multimode_controller=not a.startswith('DET')) for a in ARMS}
ROLES=[
 ('跟驰与间隙接受','none','none',False,'passive','conventional'),
 ('确定性预测与 MPC','none','none',False,'dynamic','deterministic'),
 ('无 SVO 概率预测','none','none',False,'dynamic','probability'),
 ('二值让行意图','binary_intent','online',False,'dynamic','binary'),
 ('连续偏好与被动选隙','continuous','online',False,'passive','SVO'),
 ('连续偏好与主动接近','continuous','online',True,'passive','SVO'),
 ('完整多模式交互','continuous','online',True,'dynamic','multimode'),
 ('仿真真值参照','truth','none',True,'dynamic','truth')]


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',
                    encoding='utf8',newline='\n')


def match(left,right,ablation=False):
    allowed={'policy_id','display_name'} | ({'pre'} if ablation else
                           {'prediction_model','svo_mode','svo_update','multimode_controller'})
    if left.keys()!=right.keys() or any(left[k]!=right[k] for k in left if k not in allowed):
        raise ValueError('authority, inputs, budget or factors differ')
    if any(x.get('is_reference_only') for x in (left,right)):
        raise ValueError('truth cannot be ranked')


def protocol():
    match(POLICIES['MIX62'],POLICIES['DET62'])
    match(POLICIES['MIX62'],POLICIES['NO_PRE62'],True)
    match(POLICIES['NO_PRE62'],POLICIES['DET0'])
    match(POLICIES['DET62'],POLICIES['DET0'],True)
    plans={}
    for i,(title,mode,update,active,gap,pred) in enumerate(ROLES):
        role='B'+str(i)
        plans[role]=dict(COMMON,scope='design_only',policy_id=role,B_role=role,display_name=title,
            svo_mode=mode,svo_update=update,active_approach=active,gap_selection=gap,
            prediction_model=pred,multimode_controller=i>=6,execution_entry=None,
            is_reference_only=i==7,truth_source='required_unavailable' if i==7 else None,
            information_set='simulator truth only' if i==7 else COMMON['information_set'],
            verified_alias=None)
    return dict(development=POLICIES,designs=plans,formal={'FULL_AP':None,'P3_AP':None},
                seeds=SEEDS,demands=DEMAND,confirmation_seeds=[],near_saturation='unverified')


def check_release():
    for folder in (OLD,OLD.parent):
        for line in (folder/'SHA256.txt').read_text().splitlines():
            digest,name=line.split()
            if sha((folder/name).read_bytes())!=digest:
                raise ValueError('changed dependency '+name)
    files=[HERE/'config62.py',HERE/'run62.py',HERE/'driver62.py',HERE/'Bridge62.cs',OLD/'SHA256.txt',OLD.parent/'SHA256.txt',
           ROOT/'stage4/weights.json',ROOT/'stage4/rev41/fit.json',ROOT/'stage4/rev41/response.py',
           ROOT/'stage4/model.py',ROOT/'stage5/rev52/queue52.py',ROOT/'study/v53.py']
    return {f.relative_to(ROOT).as_posix():sha(f.read_bytes()) for f in sorted(files)}
