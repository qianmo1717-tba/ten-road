from road import *
import shutil,zipfile,subprocess,sys
result=Path('../../outputs/rev76');result.mkdir(exist_ok=True)
rows=read('requests.csv')
assert len(rows)==len(runs)==18 and all(r['run_id']==a['run_id'] for r,a in zip(runs,rows))
code='7.6-dev-A03-01'
paths=[['A01','plan','724 runs; 30 eight-arm blocks','724 verified; 30 seeds reassigned','plan76b/seed_changes.json','PASS','A01'],
['A01','evidence','base sources identified','142 tracked equal; 33 outside HEAD','source_comparison.json','REVIEW','A01'],
['A02','routes','four paths x four types','16/16 arrived, inspect local boundaries','paths.csv','PASS','A02'],
['A02','inputs','6 common mainline sets','6 sets; 12 distinct demand files','requests.csv','PASS_SYNTHETIC','A02'],
['A03','isolated','6 tests x 2 time grids','12 isolated checks including reconstruction','regressions.csv','PASS_LOCAL_ONLY','A03'],
['A03','T02','1200 candidates','195 feasible; no mistakes against grid','T02.csv','PASS_LOCAL_ONLY','A03'],
['A03','R03_network','zero stopped displacement','R00023 2.902 m in 2.45 s','stops.csv','FAIL','A02/A03'],
['A03','distance','zero verified shortfalls','R00032/R00031 gap short by 0.105 m','margin_check.csv','FAIL','A03'],
['A03','limits','no unresolved violations','braking and strip occupancy','audit_matrix.csv','FAIL','A03'],
['A04','T03/04/06','three held periods','605 scored tracks, 3 L cases, 14 off-mask windows','offline.csv','REVIEW','A04'],
['A04','T07','receipts if available','parameter scan only','T07.csv','SCENARIO_ONLY','A04'],
['A05','T05','same-ID and donor checks','offline only, no M4/M5 real command verification','posterior.csv','PARTIAL','A05'],
['A06','PILOT','18 full runs and triplet replay','0 counted, blocked by network regressions','results.csv','HOLD','A03']]
write('gate.csv',header('gate'),[[a,code,b,c,d,e,'automated_review',f,g] for a,b,c,d,e,f,g in paths])
write('results.csv',header('results'),[[x['run_id'],0,'NOT_STARTED_SAFETY_HOLD',x['input_hash']]+['']*(len(header('results'))-5)+['gate.csv'] for x in rows])
p=subprocess.run([sys.executable,'plan76b/check_plan.py','results.csv','PILOT'],text=True,capture_output=True)
assert p.returncode and 'Flags 18' in p.stdout
Path('check_status.txt').write_text(p.stdout+p.stderr.strip().splitlines()[-1],encoding='utf8')
obj=dict(version=code,development_only=True,frozen=False,pilot_enabled=False,formal_enabled=False,model_selection=None,reference_scale=None,
 planned=18,attempted_full=0,completed=0,blocking_ids=['R03_network','distance','limits','T05_closed_loop'],planned_design=D,
 base=json.loads(Path('inventory.json').read_text())['base_head'],regression=dict(main=3000,ramp=480,seed=760101,duration_s=300,step_s=[.1,.05],simulator='SUMO 1.24.0',controller='native background tests only'),
 offline=dict(python='3.12.7',pandas='2.2.2',torch='2.12.0+cpu',numpy='1.26.4',sklearn='1.5.1',scipy='1.13.1',seeds=[11,23,47],weights={p.name:sha(p) for p in sorted(Path('weights').glob('*'))}),
 pilot_seeds=[760101,760102],scales_status='not estimated',audit_version={n:sha(Path(n)) for n in ['checks.py','swept.py','verify_events.py']})
Path('freeze.json').write_text(json.dumps(obj,indent=2),encoding='utf8')
assert len(list(Path('weights').glob('*')))==81
assert len(read('offline.csv'))==84 and len(read('posterior.csv'))==9
assert len(read('audit_matrix.csv'))==6 and len(read('paths.csv'))==16 and all(float(x['min_margin'])>0 for x in read('envelope.csv'))
assert len(read('enumeration.csv'))==1200 and len(read('regressions.csv'))==12
assert len(read('plan76b/runs.csv'))==len({x['run_id'] for x in read('plan76b/runs.csv')})==724
assert all(sha(Path('private/requests')/(x['block']+'.csv'))==x['input_hash'] for x in rows)
print('Checks OK; 18 held. No fabricated results.')
