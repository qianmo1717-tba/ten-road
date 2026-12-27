from pathlib import Path
def extend(s):
 def sub(a,b):
  nonlocal s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 sub('s1=bits[0]', '''method=args[7];
  if(method!="TREE"&&method!="FIRST"&&method!="LARGEST"&&method!="MPC")throw new Exception("planner");
  actual=new StreamWriter("actual.csv");actual.WriteLine("t,id,lane,target,request,limited,physical,a_real");
  plans=new StreamWriter("plans.csv");plans.WriteLine("t,id,planner,slot,rear,front,j,time,gap,cost,feasible,selected");
  s1=bits[0]''')
 sub('forecast,options,loads,actions,signs','forecast,options,loads,actions,signs,actual,plans')
 sub(' static double Tree(',Path('ctrl.part').read_text()+'\n static double Tree(')
 sub('var sw=System.Diagnostics.Stopwatch.StartNew();Predict(a,b,f);','''var sw=System.Diagnostics.Stopwatch.StartNew();Predict(a,b,f);
  if(method!="TREE")return Alternate(a,b,f,cap,sw);''')
 sub('if(ms>200){timeouts++;choose=-1;}','''plans.WriteLine("{0},{1},TREE,{2},{3},{4},{5},,,{6},{7},{8}",now,a.id,bslot,bslot<0?"":Id(bslot==0?b:rear),bslot<0?"":Id(bslot==0?f:b),choose,best,fit>0?1:0,ms<=200&&fit>0?1:0);
  if(ms>200){timeouts++;choose=-1;}''')
 sub('a.v=Math.Max(0,a.v+h*desired);','''a.v=Math.Max(0,a.v+h*desired);
   if(a.ap&&a.merge<0&&a.x>=-140)actual.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",now,a.id,a.l,a.to,a.advice,a.acc,a.next,(a.v-a.v0)/h);''')
 sub('&&Try(a,1,"merge")','&&Attempt(a)')
 sub(' static void Ramp(',''' static StreamWriter veto;
 static bool Attempt(Car a){
  bool yes=Try(a,1,"merge");
  if(a.ap)veto.WriteLine("{0},{1},{2},{3},{4}",now,a.id,a.x,a.v,yes?1:0);
  return yes;
 }
 static void Ramp(''')
 sub('actual=new StreamWriter','''veto=new StreamWriter("veto.csv");veto.WriteLine("t,id,x,v,allowed");
  actual=new StreamWriter''')
 sub('signs,actual,plans','signs,actual,plans,veto')
 return s
