from summarize import *
from collections import Counter
import zipfile,shutil
out=Path('../../../outputs/rev76')
fl=Path('summary/P3')
ds=read(fl/'data.csv');rr=read(fl/'results.csv')
assert len(ds)==len(rr)==18 and sum(int(z['n_unresolved'])+int(z['n_unverified'])+int(z['n_timeouts'])+int(z['n_safety']) for z in rr)==0
assert all(v['same']=='1' for v in read(fl/'replay.csv')) and len(read(fl/'replay.csv'))==36
assert len(read('regressions.csv'))==12 and all(x['verdict']=='PASS' for x in read('regressions.csv'))
assert len(read('offline.csv'))==84 and all(int(x['masked_truth'])==0 for x in read('offline.csv'))
assert all(v['identical']=='True' for i in range(2) for v in read('extras3/blind'+str(i)+'/blind.csv'))
prev=Path('previous');prev.mkdir(exist_ok=True)
for n in ['data.csv','results.csv']:shutil.copyfile('../opt1/dev02/summary/pilot06/'+n,prev/n)
shutil.copyfile('../opt1/dev02/summary/pilot01/data.csv',prev/'SUMO.csv')
for k in ['sumo_events','regression']:shutil.copyfile('../opt1/dev02/summary/'+k+'.csv',prev/(k+'.csv'))
for k in ['seed_check.json','exid_check.json','source_comparison.json','data_manifest.json','inventory.json','extract.log']:shutil.copyfile('../'+k,prev/k)
for k in ['before.json','label_audit.csv']:shutil.copyfile('../opt1/'+k,prev/k)
outcome=read(fl/'cars_all.csv');assert len(outcome)==65973
block=[];compare=[];confirmed=[];gates=[];seeds=[];mon=[];stats=[];reg=[]
for i,r in enumerate(runs):
 d=Path('P3')/r['run_id']/'attempt_01'
 x=ds[i];arm='无入口' if x['arm']=='N' else 'S'+x['arm']
 if (d/'confirm.csv').exists():
  for z in read(d/'confirm.csv'):
   assert z['seen']=='1'
   confirmed.append([i+1,*z.values()])
 if x['arm']=='111':
  y=ds[i-1];compare.append([r['q_main'],r['seed']]+[round(float(x[k])-float(y[k]),6) for k in ['L','Q','W','E_lo','M_in_h','M_pending']])
 hist=read(d/'commands.csv');y=read(d/'requests_log.csv'); ids={v['id'] for v in y if v['status']=='2'}
 for cls in ['AP','HP','AT','HT']:
  for kind in ['M','R']:
   a=[z for z in outcome if int(z['no'])==i+1 and z['sample']=='1' and z['type']==cls and z['id'][0]==kind]
   if a:stats.append([i+1,kind,cls,len(a),sum(z['id'] in ids for z in a),round(statistics.mean(float(z['delay600']) if kind=='M' else float(z['merge'])-float(z['request']) for z in a),4),round(statistics.mean(float(z['stopped_s']) for z in a),4)])
 block.append([i+1,r['q_main'],r['seed'],arm]+[x[k] for k in 'M_in_h M_pending M_slope_min M_wait95 R R_success AP merged L Q W X miss unknown E_lo E_hi gap terminal_s stationary min_margin sw_min_margin peak_ms wall'.split()])
 mon.append([i+1,r['run_id'],rr[i]['input_hash'],int(x['M'])+int(x['R']),x['X'],x['miss'],x['unknown'],x['events'],x['sw_gap'],x['sw_stress_frames'],x['timeout'],x['orphan'],'PASS'])
for i in range(6):
 d=Path('diag')/f'mix_{i}'
 r=next(z for z in read(d/'cars.csv') if z['id']=='R00023')
 reg.append([i,read(d/'stat.csv')[0]['time'],json.loads((d/'timing.json').read_text())['dt'],r['enter'],r['merge'],r['stop'],read(d/'stat.csv')[0]['events']])
write('local_test.csv','test seconds dt R23_enter R23_merge R23_stop alerts'.split(),reg)
write(fl/'PILOT_gate.csv','no run input_hash sampled planned_exit miss unknown alarm gap stress timeout orphan execution'.split(),mon)
write(fl/'confirmed.csv','no t id method seen actual target binding'.split(),confirmed)
write(fl/'paired.csv','q seed L Q W E_pp entered_per_hour pending'.split(),compare)
write(fl/'types.csv','no source type sample accepted_at_least_once main_delay_or_ramp_L stopped_full'.split(),stats)
write(out/'P3_18次验收明细.csv','编号 名义主线需求_辆每时 种子 工况 实际主线入网_辆每时 主线结束排队_辆 主线排队斜率_辆每分 主线入网等待P95_秒 入口样本 入口完成 入口自动客车 自动客车完成 L_秒 Q_辆每时 W_秒 计划驶出 已错过 未决 E下界_pct E上界_pct 净距不足帧 末端停留车秒 停车横移帧 最小动态余量_米 独立最小余量_米 树搜索最长毫秒 单次机时秒'.split(),block)
assert len(confirmed)==11911 and sum(z[3]=='S1' for z in confirmed)==847
assert sum(int(r['miss']) for r in ds)==527
assert len(read('old_pending.csv'))==526
assert all(x['status']=='COMPLETE' for x in rr)
for condition in ['3000','4000','5400']:
 b=[x for x in ds if x['q']==condition and x['arm']=='000']
 seeds.append([condition]+[max(.001,statistics.mean(float(x[k]) for x in b)) for k in ['L','W','E_lo']])
write('scale.csv',['q','L_s','W_s','E_pct'],seeds)
def gate(k,test,expected,e,path,state):
 gates.append([k,'7.6-P3',test,expected,e,path,'computed',state,'A03' if k=='A03' else k])
gate('A01','输入与版本','18 个运行号，两个开发种子','18 份哈希匹配，未使用正式种子','expected.csv','PASS')
gate('A02','路网及预约','逐车记录和同源配对','65973 条，所有 39237 个窗内样本可查','summary/P3/cars_all.csv','PASS_SYNTHETIC')
gate('A03','局部回放','双步长六项','12/12，R0009 为重构，0.05 秒插值','regressions.csv','PASS_LOCAL')
gate('A03','独立安全审计','无碰撞、净距、停车横移及越限','18 次全部为零','summary/P3/safety.csv','PASS')
gate('A04','离线训练','隔离冲突和整车切分','14 条隔离，重训 84 行，未取得真实 T07 回执','offline.csv','PASS_DEV_T07_SCENARIO')
gate('A05','历史与身份','无未来数据用作当期输入','双步长未来扰动一致，历史错配检查通过','matched.csv','PASS_DEV')
gate('A06','PILOT','18 行，零未决，重放一致','18/18，36/36，0 未决，527 错过','checkP3.log','PASS_DEV')
gate('A06','组织策略效果','不以试跑证明效果','5400 有入口错过率高，L3 未在原工况触发','summary/P3/groups.csv','REVIEW')
write('gate.csv',header('gate'),gates)
files=['step.cs','engine.py','fit.py','start.py','check.cs','deep.py','road.py','batch.py','verify.cs','summarize.py','qa.py','weights/0_T04SVO_Transformer_11.pt','weights/0_scale.npz','scale.csv','expected.csv','plan76b/design.json','plan76b/runs.csv','plan76b/check_plan.py']
conf={'version':'7.6-P3','scope':'development PILOT replay only','frozen':True,'formal_enabled':False,'org_launched':False,'primary':'independent IDM/MOBIL/quintic','historical_reference':'SUMO pilot01 only','synthetic':True,'seeds':[760101,760102],'dt':.1,'clock':[600,2400,3000],'horizon':600,'predictor':'fold 0, T04 SVO Transformer, seed 11, uniform 46-point C2; analytic fallback','excluded':'quarantine.csv','timing':'200 ms Tree, cancel on overrun','L3':'60 s, 300 s hold, 2 consecutive, 5%, projection proxy','rng':'road.py and step.cs','scales':'scale.csv; L3 fixed proxy in source, L W E recorded for later use','checksums':{p:sha(Path(p)) for p in files}}
Path('freeze.json').write_text(json.dumps(conf,indent=2))
print(len(block),len(confirmed),len(read('matched.csv')))
