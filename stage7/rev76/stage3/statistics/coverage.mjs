// Node 20+, no dependencies. Run node coverage.mjs > interval_coverage.csv
function coverage(){
let state=761228, B=1999, R=1000
function random(){state^=state<<13;state^=state>>>17;state^=state<<5;return (state>>>0)/4294967296}
const critical={10:2.262157163,30:2.045229642,60:2.000995378}
const csv=['distribution,truth,n,method,replicates,draws,coverage,mcse,mean_width,elapsed_ms']
for(let n of [10,30,60])for(let shape of ['normal','exponential_minus_1'])for(let mu of [0,-2]){
 let hit=[0,0,0,0],sum=[0,0,0,0],times=[0,0,0,0]
 function add(j,l,u){if(l<=mu&&mu<=u)hit[j]++;sum[j]+=u-l}
 // Same simulated pairs for all methods. Unit variance under both distributions.
 let samples=Array.from({length:R},()=>Float64Array.from({length:n},()=>mu+(shape=='normal'?Math.sqrt(-2*Math.log(1-random()))*Math.cos(2*Math.PI*random()):-Math.log(1-random())-1)))
 for(let j=0;j<4;j++){
 let t=Date.now(),z=new Float64Array(B)
 for(let x of samples){
 let m=0;for(let i=0;i<n;i++)m+=x[i];m/=n
 if(j===0){
 for(let b=0;b<B;b++){let v=0;for(let i=0;i<n;i++)v+=x[(random()*n)|0];z[b]=v/n}
 z.sort();add(j,z[49],z[1949])
 }else if(j===1){
 let v=0;for(let i=0;i<n;i++)v+=(x[i]-m)**2
 let w=critical[n]*Math.sqrt(v/(n*(n-1)));add(j,m-w,m+w)
 }else if(j===2){
 // Invert both one-sided sign-flip tests of the mean. A flipped subset with
 // mean <= null contributes to upper tail. Empty subset counts on both sides.
 let k=0
 for(let b=0;b<B;b++){let v=0,c=0;for(let i=0;i<n;i++)if(random()<.5){v+=x[i];c++}
 if(c)z[k++]=v/c}
 let a=z.subarray(0,k);a.sort()
 let q=Math.floor(.025*(B+1))-(B-k)-1
 if(q<0)throw Error('unbounded')
 add(j,a[q],a[k-1-q])
 }else{
 let s=0;for(let i=0;i<n;i++)s+=((n*m-x[i])/(n-1)-m)**2
 let w=1.959963985*Math.sqrt(s*(n-1)/n);add(j,m-w,m+w)
 }
 }
 times[j]=Date.now()-t
 }
 for(let j=0;j<4;j++){let p=hit[j]/R;csv.push([shape,mu,n,['paired_percentile','paired_t','sign_flip_inversion','delete_one_normal'][j],R,j%2?0:B,p,Math.sqrt(p*(1-p)/R),sum[j]/R,times[j]].join(','))}
}
return csv.join('\n')+'\n'
}
console.log(coverage().trimEnd())
