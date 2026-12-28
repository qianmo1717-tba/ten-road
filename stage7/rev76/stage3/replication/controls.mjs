// Synthetic mechanism unit tests, no historical observations or online actuation.
// Node 20+ : node controls.mjs > controlled.json
function controls(){
 const {min,max,cos,sin,abs,exp,sqrt}=Math
 const clip=(x,a,b)=>min(b,max(a,x)),need=(v,w)=>2+.36*v+1.2*max(0,v-w)
 const angles=Array.from({length:46},(_,i)=>[cos(i*Math.PI/180),sin(i*Math.PI/180)])
 const sum=a=>a.reduce((x,y)=>x+y,0)
 const p=(dx,dv,j)=>angles.map(([c,s])=>1/(1+exp((2.2+.15*max(0,dv-j))*c-4*exp(-abs(dx-16)/55)*s)))
 // One complete K window of constant speeds, no lane change, leader absent.
 // F remains behind throughout. Before update R and F both keep their speed.
 function belief(dx,dv){
   if(dx<=0||dx+dv<=0)throw Error('identity')
   const weights=p(dx+dv,dv,0).map(y=>1-y)
   return j=>{const q=p(dx,dv,j);return [sum(q)/46,sum(q.map((y,i)=>y*weights[i]))/sum(weights)]}
 }
 // Two eligible speed bids target the same human F. Only R1 has a complete
 // one-second history, R2 joined the requester set this tick. No rear obstruction.
 function market(vf){
  const vr=15,F=-194
  const bids=[-118,-160].map((r,i)=>{
   const dx=r-F,dv=vf-vr,eta=clip((65-r)/vr,.2,10)
   const slack=dx-4.8-dv*eta-need(vf,vr),relief=.1*(eta-.1)
   const b=min(max(0,-slack),relief)/max(1,vr)
   const s=.30*b/30.10445-.25*relief/vf/22.1502-.10*.5/3.5-.10
   const [p2,q]=belief(dx,dv)(0),p3=i===0?q:p2
   return {owner:'R'+(i+1),x:r,remaining:(220-3.2*vr-r)/vr,slack,benefit:b,p2,p3,
           C2:s,C3:s+.30*(p3-p2)*b/30.10445}
  })
  const win=k=>bids.slice().sort((a,b)=>b[k]-a[k]||a.remaining-b.remaining||a.owner.localeCompare(b.owner))[0].owner
  return {vf,bids,C2:win('C2'),C3:win('C3'),target:'F',bothAdvice:-.5}
 }
 const positive=market(25),zero=market(15)
 if(positive.C2===positive.C3||zero.C2!==zero.C3||zero.bids.some(a=>a.benefit!==0))throw Error('M4 control')
 function tree(x,v,w,d){
  const probs=belief(d,w-v),options=[]
  for(let slot=0;slot<2;slot++)for(let j=-1;j<=1;j++){
   const [p2,p3]=slot?[0,0]:probs(j)
   const costs=[0,1].map(y=>{
    let best=1e9
    for(let u=-1;u<=1;u++){
     const V=clip(v+j+u,0,100/3.6),X=x+2*v+1.5*j+.5*u
     if(X+V*V/6+3>202)continue
     const t=clip((65-X)/max(3,V),0,8),xm=X+t*V
     const g1=slot?x-d+w*(t+2)-4.8-xm-need(V,w):150
     const g2=slot?150:xm-4.8-(x-d)-w*(t+2)+y*(1+t)-need(w-y,V)
     const risk=max(0,10-min(g1,g2))
     best=min(best,1.6*t+.04*risk*risk+.25*abs(u)+.18*abs(j)+.1*max(0,10-V))
    }
    return best
   })
   if(max(...costs)<1e9)options.push({slot,j,p2,p3,C2:costs[0]+p2*(costs[1]-costs[0]),C3:costs[0]+p3*(costs[1]-costs[0])})
  }
  const cap=clip(1.3*(min(16.5,sqrt(3*(139-x)))-v),-3.4,2)
  const win=k=>{
   const [a,b]=options.slice().sort((a,b)=>a[k]-b[k])
   const advice=min(cap,a.j),biased=clip(advice+.75,-3.4,cap)
   return {...a,margin:b[k]-a[k],advice,biased,command:clip(biased,-.4,.4)}
  }
  return {x,v,w,d,C2:win('C2'),C3:win('C3')}
 }
 let n=0,choice=0,first=0,advice=0,command=0,example=null
 // Pre-merge ramp, no ramp leader, rear F, no second rear or mainline front.
 for(let x=-90;x<=-5;x+=5)for(let v of [8,10,12,14,16])
 for(let w of [10,12,14,16,18,20,22,24,26])for(let d=5;d<=100;d+=1){
  if(d+w-v<=0)continue
  const z=tree(x,v,w,d),a=z.C2,b=z.C3
  n++;choice+=a.slot!==b.slot||a.j!==b.j;first+=a.j!==b.j;advice+=a.advice!==b.advice
  if(a.command!==b.command){command++;if(!example||min(a.margin,b.margin)>min(example.C2.margin,example.C3.margin))example=z}
 }
 return {source:'constructed, fallback likelihood, one K, no network or plant',positive,zero,M5:{n,choice,first,advice,command,example}}
}
console.log(JSON.stringify(controls(),null,2))
