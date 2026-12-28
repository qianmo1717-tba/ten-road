// Node 20+, in stage3/replication. Operates on Git-tracked metadata only.
import {readFileSync,writeFileSync} from 'node:fs'
function audit(read){
 const get=path=>{
  const v=read('v22/tables/'+path+'.csv').trim().split(/\r?\n/),h=v.shift().split(',')
  return v.map(l=>{const a=Array.from((l+',').matchAll(/("(?:[^"]|"")*"|[^,]*),/g),m=>m[1].replace(/^"|"$/g,''))
    if(h.length!==a.length)throw Error(path)
    return Object.fromEntries(h.map((k,i)=>[k,a[i]]))
  })
 }
 const runs=get('runs'),pairs=get('causal_display'),prefix=get('prefix'),inv=get('inventory')
 const check=x=>{if(!x)throw Error('key, pairing or digest mismatch')}
 const one=xs=>{check(xs.length===1);return xs[0]}
 let d={},raw=[],summary=[],requests=[]
 for(let seed of ['1761003','1761004','1761005']){
  let hash=new Set(),states=new Set()
  for(let world of ['HOMO','BIMODAL','UNIF']){
   let group='4000_'+seed+'_'+world,uid=group+'_keep'
   const r=one(runs.filter(x=>x.study_id===uid))
   check(r.status==='COMPLETE'&&r.q_main==='4000'&&r.arm==='111'&&r.seed===seed&&r.planner==='TREE'&&r.world22===world)
   const manifest=inv.filter(v=>v.path.startsWith(r.audit_path+'/'))
   const st=one(manifest.filter(v=>v.path.endsWith('/states.bin')))
   check(manifest.length===29&&st.sha256===r.states)
   hash.add(r.input_hash);states.add(r.states)
   for(let m of manifest)raw.push({path:'v22/'+m.path,bytes:m.bytes,sha256:m.sha256})
   summary.push({study_id:uid,input_sha256:r.input_hash,states_sha256:r.states,files:manifest.length,bytes:manifest.reduce((a,z)=>a+Number(z.bytes),0),old_calls:r.calls,old_timeouts:r.n_timeouts,old_safety:r.n_safety,old_unresolved:r.n_unresolved,old_msmax:r.msmax,old_sweep:r.sweep_margin,replication:'NOT_RUN'})
   for(let window of ['near','far']){
    const key=x=>x.group===group&&x.window===window
    const p=one(pairs.filter(key)),a=one(prefix.filter(key))
    check(a.hash_keep===a.hash_drop&&a.t===p.t&&a.F===p.F&&a.R===p.R&&a.P===p.P)
    requests.push({group,window,t:p.t,R:p.R,F:p.F,x:p.x,prefix:a.hash_keep,physical:p.physical,use10:p.use10,use30:p.use30,affected_R:p.affected_R,affected_others:p.affected_others})
   }
  }
  check(hash.size===1&&states.size===3)
 }
 for(let [k,v] of Object.entries({required_inputs:raw,source_checks:summary,old_withdrawals:requests})){
   const h=Object.keys(v[0])
   d[k+'.csv']=[h.join(','),...v.map(r=>h.map(j=>r[j]).join(','))].join('\n')+'\n'
 }
 return d
}
for(const [name,data] of Object.entries(audit(k=>readFileSync('../../'+k,'utf8'))))writeFileSync(name,data)
