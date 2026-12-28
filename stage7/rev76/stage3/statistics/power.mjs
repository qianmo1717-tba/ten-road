// Development-only sensitivity, known covariance normal approximation. Node 20+.
import {readFileSync} from 'node:fs'
function power(csv){
 const rows=csv.trim().split(/\r?\n/),head=rows.shift().split(',')
 const obs=rows.filter(s=>s.startsWith('ORG,4000,111-000,')).map(s=>{
  const r=s.split(',')
  return ['L','Q','W','E'].map((k,i)=>+r[head.indexOf(k)]*(i===1?1:-1))
 })
 if(obs.length!==10)throw Error('expected ten pairs')
 const sum=x=>x.reduce((a,b)=>a+b,0)
 const cols=[0,1,2,3].map(j=>obs.map(r=>r[j]))
 const centered=cols.map(x=>x.map(y=>y-sum(x)/10))
 const sd=centered.map(x=>Math.sqrt(sum(x.map(y=>y*y))/9))
 if(sd.some(v=>!(v>0)))throw Error('degenerate')
 let rng=7612281
 function U(){rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;return (rng>>>0)/4294967296}
 const normal=()=>Math.sqrt(-2*Math.log(1-U()))*Math.cos(2*Math.PI*U())
 const M=20000,crit=2.128045234 // 1-alpha/3, one-sided
 const noise=Array.from({length:M},()=>{
  let z=Array.from({length:10},normal)
  return centered.map((x,j)=>sum(x.map((v,i)=>v*z[i]))/(3*sd[j]))
 })
 const lines=['pairs,advantage_protection_sd,delta_L_s,delta_Q_vph,delta_W_s,delta_E_pp,joint_power,mcse']
 for(let k of [0,.25,.5])for(let n of [10,30,60,90,120,180,240,300]){
  let ok=0,delta=[2/sd[0],k,k,k]
  for(let z of noise)ok+=z.every((y,i)=>y+Math.sqrt(n)*delta[i]>crit)
  const p=ok/M
  lines.push([n,k,-2,k*sd[1],-k*sd[2],-k*sd[3],p,Math.sqrt(p*(1-p)/M)].join(','))
 }
 return lines.join('\n')+'\n'
}
console.log(power(readFileSync('historical_pairs.csv','utf8')).trimEnd())
