from diagnose21 import *
def change(kind):
 s=Path('step.cs').read_text()
 def sub(a,b):
  nonlocal s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 def section(a,b,v):
  nonlocal s
  i=s.index(a);j=s.index(b,i+1);s=s[:i]+v+'\n'+s[j:]
 sub('static bool Try(Car a,int to,string reason){','static bool Try(Car a,int to,string reason,bool commit=true){')
 sub('if(to==6)a.divert=true;','if(commit&&to==6)a.divert=true;')
 sub('a.orig=a.l;a.to=to;', 'if(!commit)return true;a.orig=a.l;a.to=to;')
 sub(' static void Ramp(',probe[probe.index(' static StreamWriter tr;'):probe.index(' static string faultId')]+probe[probe.index(' static void Snap'):]+Path('rank.part').read_text()+'\n static void Ramp(')
 sub('Car tail,lead,b,f;Pair(a,0,out tail,out lead);Pair(a,1,out b,out f);','Car tail,lead,b,f;Pair(a,0,out tail,out lead);Pair(a,1,out b,out f);Snap(a,b,f,lead);')
 section('   string result=status==0?', '  if(a.x< -140)return;', '''   if(status==2)QueueBid(a,b,2,"S3");
   else actions.WriteLine("{0},S3,{1},{2},{3},{4},{5},{6}",now,b.id,a.id,status,status==0?"lost":"refused",b.l,2);
  }''')
 sub('bool done=a.x>=begin&&Try(a,a.l-1,guided?"S1":"route");','''bool offered=guided&&a.x>=begin;
  bool done=offered?Try(a,a.l-1,"S1",false):a.x>=begin&&Try(a,a.l-1,"route");
  if(offered)QueueBid(a,a,a.l-1,"S1");''')
 sub('if(issue&&(n%N==0||done&&guided))','if(issue&&!offered&&n%N==0)')
 sub('if(a.l==0&&a.to<0)Ramp(a);}', 'if(a.l==0&&a.to<0)Ramp(a);}\n  Resolve();')
 sub('if(ms>200){timeouts++;choose=-1;}', 'choose=Backup(a,cap,ms,choose);')
 sub('fusion=args.Length>=8;', '''if(args.Length==1&&args[0]=="test"){Unit();return;}
  fusion=args.Length>=8;
  string volume=Path.GetFileName(args[2]).Split('_')[0];
  scaleL=volume=="3000"?29.85285:volume=="4000"?30.10445:47.7007;
  scaleW=volume=="3000"?11.784:volume=="4000"?22.1502:148.2348;
  scaleE=(volume=="3000"?2.128:volume=="4000"?.76715:47.55305)/100;
  ranks=new StreamWriter("rank.csv");ranks.WriteLine("t,scheme,owner,target,resource,value,remaining,rank,result");
  rollback=new StreamWriter("rollback.csv");rollback.WriteLine("t,id,ms,expired,fallback,x,v");
  tr=new StreamWriter("gap.csv");tr.WriteLine("t,R,F,P,x,v,lo,hi,geometry,ready,wait,lead,pred,dt");''')
 sub('forecast,options,loads,actions,signs','forecast,options,loads,actions,signs,ranks,rollback,tr')
 if kind=='CTRL':
  section(' static double Tree(', ' static StreamWriter tr;',Path('shared.part').read_text())
  sub('&&Try(a,1,"merge")','&&Attempt(a)')
  sub('signs,ranks,rollback,tr','signs,ranks,rollback,tr,sets,choices,veto,actual')
  sub('actions=new StreamWriter','''method=args[7];
  if(method!="TREE"&&method!="MPC"&&method!="FIRST"&&method!="LARGEST")throw new Exception("method");
  sets=new StreamWriter("set.csv");sets.WriteLine("t,id,key,back,front,arrival,gap,base,expected,p");
  choices=new StreamWriter("choices.csv");choices.WriteLine("t,id,planner,n,TREE,MPC,FIRST,LARGEST,selected,back,front,cap,x,ms,tj,mj");
  veto=new StreamWriter("veto.csv");veto.WriteLine("t,id,x,v,allowed");
  actual=new StreamWriter("actual.csv");actual.WriteLine("t,id,lane,target,request,limited,physical,a_real");
  actions=new StreamWriter''')
  sub('a.v=Math.Max(0,a.v+h*desired);','''a.v=Math.Max(0,a.v+h*desired);
   if(a.ap&&a.merge<0&&a.x>=-140)actual.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",now,a.id,a.l,a.to,a.advice,a.acc,a.next,(a.v-a.v0)/h);''')
 build('V'+kind,s)
 subprocess.run(['model/V'+kind+'.exe','test'],check=True)
if __name__=='__main__':
 for m in ['ORG','CTRL']:change(m)

