// Run from stage7/rev76/stage3/statistics with node analysis.mjs, after checkout.
import {readFileSync,writeFileSync} from 'node:fs'
function analyse(read){
 const files={}
 function table(name){
  const data=read(name).replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  const h=data.shift().split(',')
  return data.map(row=>{
    const v=Array.from((row+',').matchAll(/("(?:[^"]|"")*"|[^,]*),/g),m=>m[1].replace(/^"|"$/g,'').replaceAll('""','"'))
    if(v.length!==h.length)throw Error(name+' csv format')
    return Object.fromEntries(h.map((k,i)=>[k,v[i]]))
  })
 }
 function emit(k,rows){
  const col=Object.keys(rows[0])
  files[k+'.csv']=[col.join(','),...rows.map(r=>col.map(j=>String(r[j]??'').replaceAll(',','+')).join(','))].join('\n')+'\n'
 }
 const plan=table('work/plan76b/runs.csv'),pilot=table('exit4/pilot18.csv'),link1=table('work/tables/results.csv'),link2=table('v21/results/v21_results.csv'),grid=table('v22/tables/stage3_grid.csv')
 const check=(ok,msg)=>{if(!ok)throw Error(msg)}
 const one=a=>{check(a.length===1,'key multiplicity '+a.length);return a[0]}
 check(new Set(plan.map(r=>r.run_id)).size===724&&plan.length===724&&link1.length===340&&link2.length===280&&pilot.length===18,'denominator')
 const index=plan.map(z=>{
  let r,source='pending'
  if(z.batch==='PILOT'){
   r=one(pilot.filter(a=>a.seed===z.seed&&a.demand===z.q_main&&a.arm===(z.case==='NORAMP'?'N':z.strategy.slice(1))))
   source='P3'
  }else if(['ORG','CTRL','L3'].includes(z.batch)){
   source=z.batch==='L3'?'Link1':'Link2'
   r=one((z.batch==='L3'?link1:link2).filter(a=>a.run_id===z.run_id))
   check(r.status==='COMPLETE','old status')
  }
  return {run_id:z.run_id,batch:z.batch,seed:z.seed,source,status:r?'COMPLETE':'NOT_RUN',L:r?.L,Q:r?.Q_through??r?.Q,W:r?.W,E:r?.E_lo??r?.E,E_hi:r?.E_hi,unresolved:r?.unknown??r?.n_unresolved,timeout:r?.timeout??r?.n_timeouts,safety:r?.events??r?.n_safety,flag:r?.flag}
 })
 check(index.filter(r=>r.status==='COMPLETE').length===358,'history')
 emit('run_index',index)
 const info=[],layer=[],stress=[],keys=new Set(plan.map(z=>z.run_id))
 const blank={L:'',Q:'',W:'',E:''}
 for(let p of grid){
  check(p.A===p.C2&&p.D===p.C3&&['C0','C1','C2','C3','C4','B','C'].every(k=>keys.has(p[k])),'grid')
  for(let [a,b] of [['C3','C1'],['C3','C2'],['C3','C4'],['C3','C0'],['C2','C1']])info.push({world:p.world,seed:p.seed,contrast:a+'-'+b,test:p[a],ref:p[b],status:'NOT_RUN',...blank})
  for(let effect of ['B-A','C-A','D-B-C+A','D-A'])layer.push({world:p.world,seed:p.seed,effect,A:p.A,B:p.B,C:p.C,D:p.D,status:'NOT_RUN',...blank})
 }
 for(let z of plan.filter(x=>x.batch==='STRESS'&&x.strategy==='S111')){
  function get(c,s){return one(plan.filter(x=>x.batch==='STRESS'&&x.seed===z.seed&&x.case===c&&x.strategy===s)).run_id}
  stress.push({case:z.case,seed:z.seed,test:z.run_id,ref:get(z.case,'S000'),base_test:get('BASE','S111'),base_ref:get('BASE','S000'),status:'NOT_RUN',...blank,did_L:'',did_Q:'',did_W:'',did_E:''})
 }
 check(info.length===150&&layer.length===120&&stress.length===78,'design')
 emit('info_design',info);emit('layer_design',layer);emit('stress_design',stress)
 const mean=a=>a.reduce((x,y)=>x+y,0)/a.length
 const metrics=['L','Q','W','E','E_hi']
 const raw=[],ci=[]
 let state=7612026
 function rng(){state^=state<<13;state^=state>>>17;state^=state<<5;return (state>>>0)/4294967296}
 const ids=Uint8Array.from({length:200000},()=>Math.floor(10*rng()))
 const comparisons=[]
 for(let q of ['3000','4000','5400'])for(let k of ['000','101','110','011'])comparisons.push(['ORG',q,'111',k])
 for(let k of ['FIRST','MPC','LARGEST'])comparisons.push(['CTRL','4000','TREE',k])
 for(let k of ['PASS','MIX','SHARE','GAIN2','GAIN10'])comparisons.push(['L3','4000','OPT',k])
 for(let [batch,q,a,b] of comparisons){
  const field={ORG:'arm',CTRL:'planner',L3:'case'}[batch]
  const rs=(batch==='L3'?link1:link2).filter(r=>r.batch===batch&&r.q_main===q)
  const common={batch,q,contrast:a+'-'+b}
  const samples=[]
  for(let seed of [...new Set(rs.map(x=>x.seed))].sort()){
   const select=x=>one(rs.filter(r=>r[field]===x&&r.seed===seed))
   const u=select(a),v=select(b)
   check(u.input_hash===v.input_hash,seed+' mismatch')
   const diff=Object.fromEntries(metrics.map(k=>[k,+u[k]-v[k]]))
   check(Object.values(diff).every(Number.isFinite),'NA')
   samples.push(diff)
   raw.push({...common,seed,test:u.run_id,ref:v.run_id,flag_test:u.flag,flag_ref:v.flag,...diff})
  }
  check(samples.length===10,'blocks')
  for(let k of metrics){
   const v=samples.map(x=>x[k]),m=mean(v),bts=new Float64Array(20000)
   for(let t=0;t<20000;t++){let s=0;for(let j=0;j<10;j++)s+=v[ids[t*10+j]];bts[t]=s/10}
   bts.sort()
   const sd=Math.sqrt(v.reduce((s,x)=>s+(x-m)**2,0)/9)
   ci.push({...common,metric:k,n:10,mean:m,sd,lower:bts[499],upper:bts[19499],lower_one_sided:bts[999],upper_one_sided:bts[18999],neg:v.filter(x=>x<0).length,zero:v.filter(x=>x===0).length,pos:v.filter(x=>x>0).length})
  }
 }
 emit('historical_pairs',raw);emit('historical_intervals',ci)
 return files
}
for(const [name,s] of Object.entries(analyse(p=>readFileSync('../../'+p,'utf8'))))writeFileSync(name,s)
