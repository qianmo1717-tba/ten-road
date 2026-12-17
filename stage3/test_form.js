// Node.js test harness. Runs the embedded JavaScript against an in-memory DOM stub.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const assert=require('node:assert/strict');
const js=fs.readFileSync(path.join(__dirname,'3B','pilot.html'),'utf8').split('<script>')[1].split('</script>')[0];
async function run(group){
  let buttons=[],blob,first=true,el={};
  function node(){return {value:'',checked:false,setAttribute(){},click(){},set innerHTML(x){
    buttons=[...x.matchAll(/data-b="([KYLA])"/g)].map(m=>({dataset:{b:m[1]},setAttribute(){}}));
    for(const m of x.matchAll(/id="([a-z0-9]+)"/g))el[m[1]]=node()
  }}}
  el.view=node();el.stop=node();
  const ctx={crypto:{randomUUID:()=>crypto.randomUUID(),getRandomValues:a=>{
      if(first){first=false;a[0]=group*2**28;return a}return crypto.getRandomValues(a)}},
    performance,Blob,URL:{createObjectURL:b=>{blob=b;return 'test'},revokeObjectURL(){}},
    setTimeout:fn=>fn(),document:{getElementById:id=>el[id],createElement:node,querySelectorAll:()=>buttons},
    window:{scrollTo(){}},confirm:()=>true};
  vm.runInNewContext(js,ctx);
  el.begin.onclick();assert.ok(!el.test);el.ok.checked=true;el.begin.onclick();
  el.test.onclick();el.q0.value='1';el.q1.value='2';el.q2.value='0';el.test.onclick();
  for(let i=0;i<15;i++){
    assert.ok(buttons.length>0);buttons[0].onclick();assert.ok(el.next.disabled);
    el.why.value='自身时间';el.why.onchange();assert.ok(!el.next.disabled);el.next.onclick()
  }
  el.save.onclick();const data=JSON.parse(await blob.text());
  assert.equal(data.group,group);assert.equal(data.miss,1);assert.equal(data.log.length,15);
  const repeats=data.log.filter(r=>r.id==='C2');
  assert.equal(repeats.length,2);assert.ok(repeats[0].index<=4&&repeats[1].index>=12);
  assert.ok(data.log.every(r=>r.display.includes(r.choice)));
  assert.equal(data.log.find(r=>r.id==='F1').choice,'K');assert.equal(data.log.find(r=>r.id==='F2').choice,'Y');
  el.stop.onclick();assert.equal(vm.runInNewContext('log.length',ctx),0)
}
(async()=>{for(let g=0;g<16;g++)await run(g);console.log('16 blocks: consent, quiz, randomization, responses, JSON and exit passed')})()
