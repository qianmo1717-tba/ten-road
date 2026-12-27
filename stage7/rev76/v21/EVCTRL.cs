// 7.6.2 Synchronous IDM with shared occupancy and quintic lateral paths.
using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Globalization;

class Car{
 public string id,type,lane="";
 public bool ramp,exit,truck,ap,human,visible,auth,signaled,divert,command,seen,ended,accept;
 public double[,] H=new double[20,5];public int hist;public double reduce,baseline,actual,requestA=100;public int watchS; public bool Delivered(int second){
  if(!visible||type=="AT")return false;
  return ((rand+second/10*104729L)%2147483647L)*48271L%2147483647L<1073741824L;
 }
 public Car projected;public double crossing=-1;public int sourceLane,l,to,orig,init,n,changes;
 public double len,w,T,v,x,y,v0,x0,y0,a,acc,theta,req,entered=-1,pass=-1,merge=-1,stop,end=-1,start=-1,last=-50,wait,at=-1,limit,advice,linger,min=1e6;
 public long rand;public double next;
 public Car(string line){
  var z=line.Split(',');id=z[2];type=z[5];ramp=z[3]=="R";exit=z[4]=="X";truck=type[1]=='T';human=type[0]=='H';ap=ramp&&type=="AP";auth=z[7]=="1";visible=z[8]=="1";
  req=double.Parse(z[9]);init=int.Parse(z[11]);theta=double.Parse(z[12]);rand=long.Parse(z[13]);len=truck?16.5:4.8;w=truck?2.5:1.8;T=truck?2:1.5;limit=truck?25:100/3.6;to=-1;
 }
 public bool Coop(int second){
  if(type=="AT"||!visible)return false;
  long u=(rand+second/10*104729L)%2147483647L;u=u*48271L%2147483647L;
  if(u>=1073741824L)return false;
  if(auth)return true;
  return human&&(u*48271L%2147483647L<1073741824L);
 }
}
class Live{
 static Dictionary<string,Car> all=new Dictionary<string,Car>();
 static List<Car> active=new List<Car>();
 static List<Car>[] lane=new List<Car>[7];
 static double[] Y={-1.75,1.875,5.625,9.375,13.625,17.375,-1.75};
 static double now,h,until,margin=1e5,minGap=1e5,peak,hold,clearStart=-1;static int n,N,flag,mode=0,hit,seq,close,halt,wrong,body,brake,station,strip,taper,jerk,timeouts,cross,endwait,orphan,collide,unseen,count;
 static bool s1,s2,s3;
 static StreamWriter watch,events,dec,l3,queue,ctrl;
 static BinaryWriter raw,send;static BinaryReader receive;
 static StreamWriter actions,forecast,signs,options,loads;
 static bool fusion,reference;
 static double[] marker={1200,2200,3200,3700,3955,4055,4200};
 static void Observe(Car a){
  if(a.exit)foreach(var s in marker)if(a.x0<s&&a.x>=s)signs.WriteLine("{0},{1},{2},{3},{4},{5:F3}",now,a.id,s,a.l,a.to,a.v);
  if(n%(N/10)!=0||a.x>500)return;
  int i=a.hist++%20;
  a.H[i,0]=a.v;a.H[i,1]=a.a;a.H[i,2]=a.x-a.len/2;a.H[i,3]=17.875-a.y;a.H[i,4]=6-a.l;
 }
 static double[] logits;static Car receptive;
 static void Predict(Car a,Car b,Car f){
  logits=null;receptive=b;
  if(!fusion||b==null||!b.human||b.hist<20||a.hist<20||f!=null&&f.hist<20)return;
  double end=b.x-b.len/2;
  for(int k=0;k<20;k++){
   int i=(b.hist+k)%20,j=(a.hist+k)%20,m=f==null?0:(f.hist+k)%20;
   double[] x={b.H[i,0],b.H[i,1],b.H[i,2]-end,b.H[i,3],b.len,b.H[i,4],b.truck?1:0,a.H[j,0]-b.H[i,0],a.H[j,1],a.H[j,2]-b.H[i,2],a.H[j,3]-b.H[i,3],a.len,a.H[j,4],f==null?200:f.H[m,2]-b.H[i,2]-(f.len+b.len)*.5,f==null?0:f.H[m,0]-b.H[i,0],f==null?0:f.H[m,1],f==null?0:f.len,f==null?0:f.H[m,4],f==null?1:0};
   foreach(double v in x)send.Write((float)v);
  }
  send.Flush();logits=new double[4];for(int k=0;k<4;k++)logits[k]=receive.ReadSingle();
  Car u,vv;Pair(b,2,out u,out vv);
  if(b.to>=0||!Follow(u,b)||!Follow(b,vv))logits[2]=-100;
  if(b.v<.3||b.a<-(b.truck?2:3))logits[1]=-100;
  if(b.v>=b.limit-.1||f!=null&&IDM(b,f)<0)logits[3]=-100;
  forecast.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",now,a.id,b.id,f==null?"":f.id,logits[0],logits[1],logits[2],logits[3]);
 }
 static int cmp(Car a,Car b){return a.x==b.x?String.CompareOrdinal(a.id,b.id):a.x.CompareTo(b.x);}
 static void Add(int j,Car a){lane[j].Add(a);}
 static void Alert(string kind,Car a,Car b,double m){
  if(flag++<5000)events.WriteLine("{0},{1},{2},{3},{4:F5},{5:F4},{6:F4},{7:F4},{8},{9:F5}",now,kind,a.id,b==null?"":b.id,a.x,a.y,a.v,a.a,a.lane,m);
 }
 static double Gap(Car a,Car b){return b.x-b.len-a.x;}
 static double Need(double r,double f){return 2+.36*r+1.2*Math.Max(0,r-f);}
 static void Sense(Car a){
  if(!a.seen){a.seen=true;a.entered=now;a.x0=a.x;a.y0=a.y;a.v0=a.v;}
  if(a.to>=0){
   double z=Clip((now-a.start)/3,0,1);
   a.y=Y[a.orig]+(Y[a.to]-Y[a.orig])*z*z*z*(10+z*(-15+6*z));
   if(z>=1-1e-8)a.l=a.to;
  }
  a.lane=(a.l==6?"X":a.l==0?"R":"L")+a.l;
  double acc=(a.v-a.v0)/h;
  if(Math.Min(a.v,a.v0)<.01&&Math.Abs(a.y-a.y0)>.000001){station++;Alert("static",a,null,a.y-a.y0);}
  if(acc<-(a.truck?2.5:3.5)-.001){brake++;Alert("brake",a,null,acc);}
  if(a.ap&&a.command&&a.merge<0&&Math.Abs(acc-a.a)>4*h+.001){jerk++;Alert("jerk",a,null,(acc-a.a)/h);}
  a.a=acc;Observe(a);
  if(a.v<.1)a.wait+=h;
  if(a.ramp&&a.x>=150&&a.x<320&&a.y<a.w/2&&a.v<.1){a.stop+=h;endwait++;}
  if(a.x>=3400&&a.x0-a.len<4200&&Math.Min(a.y,a.y0)-a.w/2<11.75&&Math.Max(a.y,a.y0)+a.w/2>11.25){strip++;Alert("solid",a,null,0);}
  if(a.x>=0&&a.x<=320||a.x>=3900&&a.x<4220){
   double width=3.5*Math.Max(0,Math.Min(1,a.x<=320?(320-a.x)/90:(a.x-a.len-3955)/100));
   if(a.y-a.w/2+width<-.0001){taper++;Alert("edge",a,null,a.y-a.w/2+width);}
  }
  if(a.truck&&a.l>=4&&a.l<=5){wrong++;Alert("truck",a,null,0);}
  if(a.to>=0){
   if(Math.Abs(Y[a.to]-a.y)<.002&&a.l==a.to){a.to=-1;a.last=now;}
   else if(now-a.start>3.1){wrong++;Alert("lane_timeout",a,null,a.start);}
  }
  if(a.ramp&&a.merge<0){
   if(a.l==1&&a.y>=a.w/2&&a.y<=3.75-a.w/2){if(a.at<0)a.at=now;if(now-a.at>=1-.00001)a.merge=now;}
   else a.at=-1;
  }
  if(a.x>=4700&&a.pass<0)a.pass=now;
  if(a.x>4200&&a.l==6&&a.end<0)a.signaled=true;
  a.advice=100;
  Add(a.l,a);
  if(a.to>=0)Add(a.l==a.to?a.orig:a.to,a);
  if((a.ramp||a.l==1)&&a.x<340&&a.x>-250&&now<300.1&&until<=600)watch.WriteLine("{0},{1},{2:F6},{3:F6},{4:F6},{5},{6}",now,a.id,a.x,a.y,a.v,a.lane,a.to);
  
 }
 static void Audit(){
  for(int j=0;j<7;j++){
   List<Car> L=lane[j];L.Sort(cmp);
   for(int i=1;i<L.Count;i++){
    Car a=L[i-1],b=L[i];double d=Gap(a,b),m=Math.Min(d,b.x0-b.len-a.x0)-Need(Math.Max(a.v,a.v0),Math.Min(b.v,b.v0))-h*h;
    a.min=Math.Min(a.min,m);margin=Math.Min(margin,m);minGap=Math.Min(d,minGap);
    if(m<0){close++;Alert("gap",a,b,m);}
    if(d<0&&Math.Abs(a.y-b.y)<(a.w+b.w)/2){body++;Alert("body",a,b,d);}
    if(a.x0>b.x0+.001){wrong++;Alert("order",a,b,d);}
   }
  }
 }
 static void Pair(Car a,int j,out Car b,out Car f){
  b=null;f=null;
  foreach(var x in lane[j])if(x!=a){if(x.x<a.x)b=x;else{f=x;break;}}
 }
 static double IDM(Car a,Car f){
  if(a==null)return 0;
  double b=a.truck?1:2,r=a.v/(a.l>=4&&a.l<=5?33.333:a.limit),d=0;
  if(f!=null)d=(3+Math.Max(0,a.T*a.v+.5*a.v*(a.v-f.v)/Math.Sqrt(b*(a.truck?2.5:3.5))))/Math.Max(.1,Gap(a,f));
  double phi=r*r*r*r;return b*(1-(a.truck?phi*phi*phi:phi)-d*d);
 }
 static double StopReserve(Car b,Car f){
  return 2+b.v*b.v/(b.truck?5:7)-f.v*f.v/(f.truck?5:7);
 }
 static bool Follow(Car b,Car f){
  if(b==null||f==null)return true;
  double gap=Gap(b,f),dv=Math.Max(0,b.v-f.v);
  double bound=Need(b.v,f.v)+1.8+dv*2.6;
  return gap>StopReserve(b,f)+2.5&&gap>Math.Max(bound,4.8+b.v*.75+dv*dv/4)&&IDM(b,f)>-(b.truck?2.1:2.7);
 }
 static bool Try(Car a,int to,string reason,bool commit=true){
  if(a.to>=0||a.v<1.6||a.l==to||now-a.last<1.2||to<1||to>6)return false;
  if(to==3&&a.truck&&mode!=0||a.truck&&(to==4||to==5))return false;
  if((a.l==3&&to==4||a.l==4&&to==3)&&a.x>=3280&&a.x-a.len<=4200)return false;
  if(a.l==0&&(a.x<a.len||a.x+3.2*a.v+10>230))return false;
  if(to==6&&(a.x<4020||a.x>4095||a.l!=1))return false;
  Car b,f;Pair(a,to,out b,out f);
  if(!Follow(b,a)||!Follow(a,f))return false;
  if(!a.exit&&to>1&&to<6&&(IDM(b,a)<-1.05||IDM(a,f)<-1.05||b!=null&&now-b.last<1.5||f!=null&&f.a<-.8))return false;
  if((b!=null&&b.to>=0&&a.x-b.x<85)||(f!=null&&f.to>=0&&f.x-a.x<85))return false;
  if(commit&&to==6)a.divert=true;
  if(a.l==4&&to==3&&a.v>27.778)return false;
  if(a.v<4.5&&(f!=null&&f.v<2||a.l>0))return false;
  if(!commit)return true;a.orig=a.l;a.to=to;a.start=now;a.changes++;lane[to].Add(a);lane[to].Sort(cmp);
  ctrl.WriteLine("{0},{1},{2},{3},{4},{5},{6}",now,a.id,reason,a.orig,to,b==null?"":b.id,f==null?"":f.id);return true;
 }

 static double Clip(double a,double lo,double hi){return Math.Min(hi,Math.Max(lo,a));}
 static void Review(){
  double p=0,t=0,slow=0,exit=0,r=0,hv=0,pt=0;
  foreach(Car a in active)if(a.x>=-1000){
   if(a.l==0){r++;continue;}if(a.truck)t++;else p++;
   if(a.v<14&&a.l<=3)slow++;
   if(a.visible&&a.exit&&a.x<4200)exit++;
   if(a.truck&&(a.l==3||a.to==3))hv++;
   if(a.l==3&&a.to>=0)pt++;
  }
  // 300 s fluid projection at current measured density. Normalized to first-order lane service proxies.
  double ym=Cost(true,p,t,slow,r,exit),yp=Cost(false,p,t,slow,r,exit);
  double cur=mode==0?ym:yp,alt=(mode==0?yp:ym)+.004,rel=(cur-alt)/Math.Max(.001,cur);
  int pre=mode;string why="keep";
  bool protect=mode==0?(slow<3&&t*1.6/2<65&&exit<45):true;
  why=!s2?"off":!protect?"protection":rel<=.05?"gain":now-hold<300?"hold":"confirmation";
  if(s2&&mode!=2){
   hit=rel>.05&&protect?hit+1:0;
   if(now-hold>=300&&hit>=2){
    if(mode==0){mode=2;clearStart=now;why="closing";}else{mode=0;hold=now;why="open";}hit=0;
   }
  }
  if(mode==2){
   if(hv+pt==0){mode=1;hold=now;why="passenger";}
   else if(now-clearStart>=300){mode=0;hold=now;why="expired";}
  }
  l3.WriteLine("{0},{1},{2:F4},{3:F6},{4:F6},{5:F6},{6},{7},{8},1,{9},{10}",now,pre,t/Math.Max(1,t+p),cur,alt,rel,now-hold,hv,pt,mode,why);
 }
 static double Cost(bool mix,double p,double t,double slow,double r,double x){
  double freight=t*1.6,outer=freight/(mix?2.6:2)+x/2+r,inner=p/(mix?2.4:3),scale=300.0/240;
  return scale*(.30*(outer+slow)/60+.25*(outer*outer+inner*inner)/7200+.25*x*outer/3000+.10*Math.Abs(outer-inner)/60+.10*(mix?t:p)*.001);
 }
 static void Road(){
  foreach(Car a in active){
   if(a.x< -1985||a.to>=0||a.l==6||a.l==0||a.x>4095||now-a.last<1.2)continue;
   if(a.exit&&a.l==1&&a.x>=4020){Try(a,6,"diverge");continue;}
   if(a.x>3950||a.v<4)continue;
   if(a.exit&&a.x>=1200)continue;
   if(a.l>=4&&a.x>3200)continue;
   if(a.l<=2&&a.x>=-1500&&a.x<=135&&lane[0].Count>0){
    Car u=lane[0][lane[0].Count-1];
    Car back,forward;Pair(a,a.l+1,out back,out forward);
    if(u.x>=-360&&u.x>a.x-35&&u.x-a.x<1150&&IDM(a,forward)-Math.Max(-3,IDM(a,u))>(a.l==1?-.85:-.1)&&Try(a,a.l+1,"courtesy"))continue;
   }
   if(!a.truck&&a.l<=3&&a.x< 0&&a.v>8){
    Car bk,ft;Pair(a,a.l,out bk,out ft);
    if((ft!=null&&Gap(a,ft)<125)&&Try(a,a.l+1,"MOBIL-free"))continue;
   }
   if(a.x< -540||a.x>360&&a.x<1150){
    Car b,f,c,g;Pair(a,a.l,out b,out f);
    if(f==null||Gap(a,f)>95||a.v+1<f.v)continue;
    int j=a.l+1;if(j>(a.truck?3:5))j=a.l-1;if(j<=0)continue;
    Pair(a,j,out c,out g);
    double net=IDM(a,g)-IDM(a,f)+.3*(IDM(c,a)-IDM(c,g)+IDM(b,f)-IDM(b,a));
    if(net>.4&&j>a.l)Try(a,j,"MOBIL");
   }
  }
 }
 static double Likelihood(Car a,Car b,double u){
  if(b==null||!b.human)return 0;
  double p=0;
  for(int k=0;k<46;k++){
   double q=k*Math.PI/180;
   double burden=2.2+.15*Math.Max(0,b.v-a.v-u);
   double benefit=4*Math.Exp(-Math.Abs(a.x-b.x-16)/55);
   if(logits!=null&&b==receptive){
    double pressure=benefit/4,co=Math.Cos(q),si=pressure*Math.Sin(q);
    double y=Math.Exp(logits[1]-3*(.28*co-.85*si)+.15*u);
    p+=y/(Math.Exp(logits[0])+y+Math.Exp(logits[2]-3*(.45*co-si))+Math.Exp(logits[3]-3*(-.18*co+.6*si)));
   }else p+=1/(1+Math.Exp(burden*Math.Cos(q)-benefit*Math.Sin(q)));
  }return p/46;
 }
 static string method;
 static StreamWriter sets,choices,veto,actual;
 static string Id(Car a){return a==null?"":a.id;}
 class Item{public int slot,j,v;public string back,front;public double t,gap,c0,ce,p;}
 static bool Better(Item a,Item b,string policy){
  if(b==null)return true;
  if(policy=="LARGEST"&&a.gap!=b.gap)return a.gap>b.gap;
  if(policy=="MPC"&&a.c0!=b.c0)return a.c0<b.c0;
  if(policy=="TREE"&&a.ce!=b.ce)return a.ce<b.ce;
  if(a.t!=b.t)return a.t<b.t;
  int c=String.CompareOrdinal(a.back,b.back);if(c!=0)return c<0;
  c=String.CompareOrdinal(a.front,b.front);if(c!=0)return c<0;
  if(a.c0!=b.c0)return a.c0<b.c0;
  if(a.j!=b.j)return a.j<b.j;
  return a.v<b.v;
 }
 static string Key(Item z){return z==null?"none":z.slot+"/"+z.j+"/"+z.v;}
 static bool Attempt(Car a){
  bool yes=Try(a,1,"merge");
  if(a.ap)veto.WriteLine("{0},{1},{2},{3},{4}",now,a.id,a.x,a.v,yes?1:0);
  return yes;
 }
 static double Tree(Car a,Car b,Car f,double cap){
  var sw=System.Diagnostics.Stopwatch.StartNew();Predict(a,b,f);
  Car rear=null;if(b!=null){Car temp;Pair(b,1,out rear,out temp);}
  Item tree=null,mpc=null,first=null,largest=null;int count=0;
  for(int slot=0;slot<(b==null?1:2);slot++){
   Car lead=slot==0?f:b,back=slot==0?b:rear;
   for(int j=-1;j<=1;j++){
    double p=Likelihood(a,back,j);
    for(int v=-1;v<=1;v++){
     double speed=Clip(a.v+j+v,0,a.limit),x=a.x+a.v*2+1.5*j+.5*v;
     if(x+speed*speed/6+3>202&&a.x<185)continue;
     double t=Clip((65-x)/Math.Max(3,speed),0,8),xm=x+t*speed;
     double fg=lead==null?150:lead.x+lead.v*(2+t)-lead.len-xm;
     double bg=back==null?150:xm-a.len-back.x-back.v*(2+t);
     double g1=lead==null?150:fg-Need(speed,lead.v);
     double g2=back==null?150:bg-Need(back.v,speed);
     double gY=back==null?150:bg+1+t-Need(Math.Max(0,back.v-1),speed);
     if(xm<a.len||xm+3.2*speed+10>230||speed<1.6||Math.Min(g1,Math.Min(g2,gY))<=0)continue;
     double u=1.6*t+.25*Math.Abs(v)+.18*Math.Abs(j)+.1*Math.Max(0,10-speed);
     double c0=u+.04*Math.Pow(Math.Max(0,10-Math.Min(g1,g2)),2);
     double cy=u+.04*Math.Pow(Math.Max(0,10-Math.Min(g1,gY)),2);
     var z=new Item{slot=slot,j=j,v=v,back=Id(back),front=Id(lead),t=t+2,gap=fg+bg,c0=c0,ce=c0+p*(cy-c0),p=p};
     if(Better(z,tree,"TREE"))tree=z;if(Better(z,mpc,"MPC"))mpc=z;
     if(Better(z,first,"FIRST"))first=z;if(Better(z,largest,"LARGEST"))largest=z;
     count++;
     sets.WriteLine("{0},{1},{2},{3},{4},{5:R},{6:R},{7:R},{8:R},{9:R}",now,a.id,Key(z),z.back,z.front,z.t,z.gap,z.c0,z.ce,z.p);
    }
   }
  }
  Item best=method=="TREE"?tree:method=="MPC"?mpc:method=="FIRST"?first:largest;
  sw.Stop();double ms=Observed(a,sw.Elapsed.TotalMilliseconds);if(ms>peak)peak=ms;
  double choice=Backup(a,cap,ms,best==null?0:best.j);
  double ret=Math.Min(cap,choice);
  choices.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12},{13},{14},{15}",now,a.id,method,count,Key(tree),Key(mpc),Key(first),Key(largest),Key(best),best==null?"":best.back,best==null?"":best.front,cap,a.x,ms,tree==null?0:tree.j,mpc==null?0:mpc.j);
  dec.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7:F6},{8:F3},{9:F6},{10:F4},{11:F4}",now,a.id,Id(b),Id(f),count,best==null?-1:best.slot,choice,best==null?0:best.p,best==null?1e8:method=="TREE"?best.ce:best.c0,ms,ret,a.v);
  return ret;
 }

 static StreamWriter tr;
 static void Snap(Car a,Car b,Car f,Car lead){
  if(!s3||now>3000||a.x< -280)return;
  double lo=b==null?999:Gap(b,a)-Need(b.v,a.v);
  double hi=f==null?999:Gap(a,f)-Need(a.v,f.v);
  bool baseok=a.x>=a.len&&a.x+3.2*a.v+10<=230&&a.v>=1.6;
  bool wait=lead!=null&&!(lead.to==1&&Gap(a,lead)>Math.Max(21,Need(a.v,lead.v)+6+Math.Max(0,a.v-lead.v)*3));
  var ready=baseok&&Follow(b,a)&&Follow(a,f);
  double dt=Clip((65-a.x)/Math.Max(3,a.v),0,10);
  double pred=Math.Min(b==null?999:lo+(a.v-b.v)*dt,f==null?999:hi+(f.v-a.v)*dt);
  tr.WriteLine("{0},{1},{2},{3},{4:F3},{5:F3},{6:F3},{7:F3},{8},{9},{10},{11},{12:F3},{13:F3}",now,a.id,b==null?"":b.id,f==null?"":f.id,a.x,a.v,lo,hi,baseok?1:0,ready?1:0,wait?1:0,lead==null?"":lead.id,pred,dt);
 }
 static StreamWriter ranks;
 class Bid{
  public Car owner,target;
  public int to;
  public string scheme,key,action;
  public double value,left;
 }
 static List<Bid> bids=new List<Bid>();
 static double scaleL,scaleW,scaleE;
 static void QueueBid(Car r,Car b,int to,string s){
  Car back,front;Pair(b,to,out back,out front);
  bool lateral=Try(b,to,s,false);
  string act=lateral?"lateral":s=="S3"&&b.l==1&&b.to<0&&b.requestA>90&&b.v>3?"speed":"blocked";
  // A speed proposal is only eligible with a safe closing rear under a two-tick deceleration.
  if(act=="speed"){
   Car prev,next;Pair(b,b.l,out prev,out next);
   if(prev!=null){
    double dist=Gap(prev,b)+.2*(b.v-prev.v)-.01;
    if(dist<Need(prev.v,b.v-.1)||dist<2+prev.v*prev.v/(prev.truck?5:7)-(b.v-.1)*(b.v-.1)/(b.truck?5:7))act="unsafe";
   }
  }
  if(act=="blocked"||act=="unsafe"){
   ranks.WriteLine("{0},{1},{2},{3},,,,-1,{4}",now,s,r.id,b.id,act);
   if(s=="S3"||n%N==0)actions.WriteLine("{0},{1},{2},{3},2,{4},{5},{6}",now,s,b.id,s=="S3"?r.id:"",act,b.l,to);
   return;
  }
  double left=Math.Max(0,(s=="S1"?(r.l>=4?3280:3890):230-3.2*r.v-10)-r.x)/Math.Max(.1,r.v);
  double benefit=0,delayCost=0,exitBenefit=0,comfort=0;
  if(s=="S3"){
   double eta=Clip((65-r.x)/Math.Max(3,r.v),.2,10);
   double slack=Gap(b,r)+(r.v-b.v)*eta-Need(b.v,r.v);
   double relief=lateral?Math.Max(0,-slack):.1*(eta-.1);
   benefit=Math.Min(Math.Max(0,-slack),relief)/Math.Max(1,r.v);
   delayCost=lateral?0:relief/Math.Max(1,b.v);
   comfort=lateral?1:.5/(b.truck?2.5:3.5);
  }else{
   exitBenefit=1/Math.Max(1,left);
   delayCost=back==null?0:Math.Max(0,IDM(back,front)-IDM(back,b))*.5/Math.Max(1,back.v);
   comfort=1;
  }
  double val=.30*benefit/scaleL-.25*delayCost/scaleW+.25*exitBenefit/scaleE-.10*comfort-.10;
  string key=act=="speed"?"A/"+b.id:"L"+to+"/"+(back==null?"-":back.id)+"/"+(front==null?"-":front.id);
  bids.Add(new Bid{owner=r,target=b,to=to,scheme=s,key=key,action=act,value=val,left=left});
 }
 static int Priority(Bid a,Bid b){
  int k=b.value.CompareTo(a.value);if(k!=0)return k;
  k=a.left.CompareTo(b.left);if(k!=0)return k;
  return String.CompareOrdinal(a.owner.id,b.owner.id);
 }
 static void Resolve(){
  if(bids.Count==0)return;
  bids.Sort(Priority);var used=new HashSet<string>();var spaces=new HashSet<string>();int i=0;
  foreach(Bid z in bids){
   Car a=z.target;
   string outcome=used.Contains(a.id)?"busy":spaces.Contains(z.key)?"space":z.action;
   if(outcome=="lateral"&&!Try(a,z.to,z.scheme))outcome="recheck";
   if(outcome=="speed")a.requestA=-.5;
   if(outcome=="lateral"||outcome=="speed"){used.Add(a.id);spaces.Add(z.key);}
   ranks.WriteLine("{0},{1},{2},{3},{4},{5:R},{6:R},{7},{8}",now,z.scheme,z.owner.id,a.id,z.key,z.value,z.left,i++,outcome);
   if(z.scheme=="S3"||n%N==0||outcome=="lateral")actions.WriteLine("{0},{1},{2},{3},2,{4},{5},{6}",now,z.scheme,a.id,z.scheme=="S3"?z.owner.id:"",outcome,a.l,z.to);
  }
  bids.Clear();
 }
 static double Observed(Car a,double ms){
    double d;if(delays.TryGetValue(a.id+"/"+now,out d)){System.Threading.Thread.Sleep((int)Math.Ceiling(d));return d;}
    return ms;
  }
  static Dictionary<string,double> delays=new Dictionary<string,double>();
  static double Backup(Car a,double cap,double ms,double selected){
  if(ms<=200)return selected;
  timeouts++;
  double fallback=Math.Min(cap,-1);
  rollback.WriteLine("{0},{1},{2},{3},{4},{5},{6}",now,a.id,ms,selected,fallback,a.x,a.v);
  return fallback;
 }
 static StreamWriter rollback;
 public static void Unit(){
  Car r=new Car("0,0,R00001,R,D,AP,A,1,1,0,0,0,-1,23");
  Car f=new Car("0,0,R00002,R,D,AP,A,1,1,0,0,0,-1,23");
  Bid a=new Bid{value=.1,left=5,owner=r},b=new Bid{value=.2,left=9,owner=f};
  if(Priority(a,b)<=0)throw new Exception("benefit");
  b.value=.1;if(Priority(a,b)>=0)throw new Exception("time");
  b.left=5;if(Priority(a,b)>=0)throw new Exception("id");
  rollback=new StreamWriter(Stream.Null);
  if(Backup(r,-2,200,1)!=1||Backup(r,-2,201,1)!=-2||Backup(r,1,201,1)!=-1||timeouts!=2)throw new Exception("deadline");
  Console.WriteLine("priority and deadline unit OK");
 }

 static void Ramp(Car a){
  Car tail,lead,b,f;Pair(a,0,out tail,out lead);Pair(a,1,out b,out f);Snap(a,b,f,lead);
  if(a.to<0&&a.x>=a.len&&(!a.ap||f==null||IDM(a,f)>Math.Min(0,a.a+.25))&&(lead==null||lead.to==1&&Gap(a,lead)>Math.Max(21,Need(a.v,lead.v)+6+Math.Max(0,a.v-lead.v)*3))&&Attempt(a))return;
  if(a.to>=0)return;
  if(s3&&a.x>=-280&&a.x<120&&n%N==0&&b!=null&&b.x>a.x-120&&b.visible&&!b.exit&&b.type!="AT"){
   int status=b.Coop((int)now)?2:b.Delivered((int)now)?1:0;
   if(status==2)QueueBid(a,b,2,"S3");
   else actions.WriteLine("{0},S3,{1},{2},{3},{4},{5},{6}",now,b.id,a.id,status,status==0?"lost":"refused",b.l,2);
  }
  if(a.x< -140)return;
  double left=142-a.x;
  double vmax=Math.Sqrt(2*(a.truck?1.35:1.5)*Math.Max(0,left-3));
  double wish=Math.Min(a.limit-.6,vmax);
  if(a.x>=100&&a.x<140&&lead==null)wish=Math.Max(wish,Math.Min(3,Math.Max(0,(140-a.x)*.48)));
  if(a.x<0)wish=Math.Min(16.5,wish);if(a.x>122&&a.x<196&&lead==null&&a.v<4&&(b==null||Gap(b,a)>5+b.v+b.v*b.v/4)&&(f==null||Gap(a,f)>7))wish=Math.Max(wish,4);
  double acc=Clip((wish-a.v)*1.3,-(a.truck?2.4:3.4),a.truck?1:2);
  if(a.ap&&a.x>=-90&&a.x<140){
   double k=Tree(a,b,f,acc);
   if(a.x<80)acc=Clip(k+.75,-3.4,acc);
  }
  if(a.x>75&&lead==null&&b!=null&&Gap(b,a)>4&&b.v>=a.v-1)b.advice=Math.Min(b.advice,Math.Max(-1.8,IDM(b,a)));
  a.advice=Math.Min(a.advice,acc);
 }
 static void RouteChoice(Car a){
  if((a.l==4&&a.x>=3280)||(a.l==5&&a.x+6*a.v>=3400))return;
  if(!a.exit||a.l<2||a.l>5||a.to>=0||a.x<1200||a.x>=3890||now-a.last<1.2)return;
  bool guided=s1&&a.Coop((int)now);
  double begin=guided?1200+(5-a.l)*120+(a.rand%7)*20:1200+(5-a.l)*200;
  bool issue=s1&&a.visible&&a.type!="AT"&&a.x>=1200+(5-a.l)*120+(a.rand%7)*20;
  bool offered=guided&&a.x>=begin;
  bool done=offered?Try(a,a.l-1,"S1",false):a.x>=begin&&Try(a,a.l-1,"route");
  if(offered)QueueBid(a,a,a.l-1,"S1");
  if(issue&&!offered&&n%N==0){
   int status=guided?2:a.Delivered((int)now)?1:0;
   actions.WriteLine("{0},S1,{1},,{2},{3},{4},{5}",now,a.id,status,status==0?"lost":status==1?"refused":done?"lateral":a.l==4&&a.x>=3280?"solid":"blocked",a.l,a.l-1);
  }
  if(a.x<begin||done)return;
  Car b,f;Pair(a,a.l-1,out b,out f);
  if(f!=null&&Gap(a,f)<115&&a.v>(a.l==2?11:13))a.advice=Math.Min(a.advice,Math.Max(-1.05,IDM(a,f)));
  if(b!=null&&b.to<0&&a.x-b.x<110&&Gap(b,a)>-2&&b.v>(a.l==2?10:12)&&b.v>a.v-3)
   b.advice=Math.Min(b.advice,Math.Max(a.l==2?-1.05:-.95,IDM(b,a)));
 }
 static void Control(){
  if(n%(60*N)==0)Review();
  if(n%N==0)Road();
  foreach(Car a in active)RouteChoice(a);
  // Exits are time sensitive. Refresh at 5Hz to avoid missing a short legal opening.
  foreach(Car a in active)if(a.exit&&a.l==1&&a.to<0&&a.x>=4020&&a.x<=4095)Try(a,6,"diverge");
  for(int j=lane[0].Count-1;j>=0;j--){Car a=lane[0][j];if(a.l==0&&a.to<0)Ramp(a);}
  Resolve();
  foreach(Car a in active){
   if(a.advice<90||a.ap&&a.x>=-140&&a.merge<0){
    double acc=a.advice<90?a.advice:1.8;
    if(a.ap&&a.merge<0){
     Car ba,fa;Pair(a,a.l,out ba,out fa);
     if(fa!=null)acc=Math.Min(acc,IDM(a,fa)-.32);
     if(a.to>=0){Pair(a,1,out ba,out fa);if(fa!=null)acc=Math.Min(acc,IDM(a,fa)-.32);}
     acc=Clip(acc,a.a-.4,a.a+.4);
    }
    a.acc=acc;
    a.command=true;
   }else if(a.command){a.command=false;}
  }
 }
 static Queue<Car>[] pending=new Queue<Car>[6];
 static List<Car> demand=new List<Car>();static int cursor;
 static double[] ready=new double[6];
 static Queue<double> trucks=new Queue<double>();
 static int Source(Car a){
  if(a.ramp)return 0;if(reference)return a.init;
  while(trucks.Count>0&&trucks.Peek()<a.req-180)trucks.Dequeue();
  if(a.truck)trucks.Enqueue(a.req);
  double spare=Clip(1-(trucks.Count*3600.0/Math.Max(30,Math.Min(180,a.req)))/3000,0,1);
  int best=a.init;double val=1e99;
  for(int k=1;k<=(a.truck?3:5);k++){
   double delay=Math.Max(0,ready[k]-a.req);
   double pref=(k==a.init?0:.21);
   double reserve=(k==1?.44:.30);
   double cost=delay+(a.truck?(k==1?.65:0):(k<=3?Math.Max(0,reserve-spare)*10:0))+pref;
   if(cost<val){val=cost;best=k;}
  }
  ready[best]=Math.Max(ready[best],a.req)+(a.truck?3.05:1.95)*(best==1?1.35:1);
  return best;
 }
 static void Admit(){
  while(cursor<demand.Count&&demand[cursor].req<=now){Car a=demand[cursor++];a.sourceLane=Source(a);pending[a.sourceLane].Enqueue(a);}
  for(int j=0;j<6;j++){
   if(pending[j].Count==0)continue;
   Car a=pending[j].Peek();
   if(j==3&&a.truck&&mode!=0)continue;
   a.x=j==0?-400:-2000;a.y=Y[j];a.l=j;a.sourceLane=j;
   double u=j==0?15.5:a.truck?21.5:22;
   if(lane[j].Count>0){
    Car f=lane[j][0];double d=Gap(a,f);
    if(d<5)continue;
    if(j>0)u=Math.Min(u,Math.Max(17,f.v));
    a.v=u;if(d<StopReserve(a,f)+2.5)continue;if(IDM(a,f)<-(a.truck?1.55:2.3)||d<.92*u+4)continue;
    if(u<2||d<Need(u,f.v)+3)continue;
   }
   a.v=u;pending[j].Dequeue();active.Add(a);Sense(a);
  }
 }
 static Car prior;
 static void Zip(){
  for(int j=1;j>=0;j--){
   var L=lane[j];
   for(int ii=L.Count-1;ii>=0;ii--){
    var a=L[ii];if(a.x< -355)break;
    if(a.crossing<0&&a.l==j&&a.x< -310){
     a.crossing=now;if(prior!=null&&prior.l!=j)a.projected=prior;prior=a;
    }
    Car f=a.projected;
    if(f==null||a.x>115||a.to>=0||f.x>220||f.l==a.l||a.l!=j||f.to==2)continue;
    double d=Gap(a,f),tau=Clip((a.x+355)/280,0,1);
    double extra=(1-tau)*(a.truck?58:42);
    double term=3+a.T*a.v+Math.Max(-a.T*a.v,.5*a.v*(a.v-f.v)/Math.Sqrt((a.truck?2.5:7)));
    double acc=(a.truck?1:2)*(1-Math.Pow(a.v/(a.truck?25:27.77),4)-Math.Pow(term/Math.Max(1,d+extra),2));
    a.next=Math.Min(a.next,Math.Max(-2,acc));
   }
  }
 }
 static void Speed(){
  foreach(Car a in active){
   double vmax=a.limit;
   if(a.l>=4&&a.l<=5&&!(a.to==3)&&!(a.exit&&a.x>860))vmax=33.333;
   if(a.to==4&&a.l==5&&!a.exit)vmax=33.333;
   if(a.l==0&&a.x<0)vmax=60/3.6;
   if(a.truck)vmax=Math.Min(vmax,25);
   if(a.l==6||a.to==6)vmax=Math.Min(vmax,Math.Sqrt(277.777777+2*(a.truck?2.38:3.2)*Math.Max(0,4195-a.x)));
   double maxa=a.truck?1:2;
   a.next=Math.Min(maxa*(1-Math.Pow(a.v/vmax,a.truck?12:4)),(vmax-a.v)/h);
   if(a.command)a.next=Math.Min(a.next,a.acc);
  }
  Zip();
  foreach(var L in lane){
   for(int i=1;i<L.Count;i++){
    Car a=L[i-1],f=L[i];double d=Gap(a,f),dv=Math.Max(0,a.v-f.v);
    a.next=Math.Min(a.next,IDM(a,f));
    if(d<StopReserve(a,f)+2.25)a.next=Math.Min(a.next,a.truck?-2.5:-3.5);
    if(d<Need(a.v,f.v)+dv*dv/3+dv*1.3+2)a.next=Math.Min(a.next,-dv-.2);
   }
  }
  foreach(Car a in active){
   if(a.requestA<90){
    double baseA=Clip(a.next,a.truck?-2.5:-3.5,a.truck?1:2);
    a.next=Math.Min(a.next,a.requestA);
    loads.WriteLine("{0},{1},{2:F6},{3:F6},{4:F6}",now,a.id,baseA,a.requestA,Math.Min(baseA,a.requestA));
    if(n%(N/5)==(N/5)-1)a.requestA=100;
   }
   a.v0=a.v;a.x0=a.x;a.y0=a.y;
   double desired=Clip(a.next,a.truck?-2.5:-3.5,a.truck?1:2);
   if(a.ap&&a.merge<0){
    desired=Math.Max(desired,-Math.Sqrt(6.5*a.v)+1.625*h);
    if(a.v<.03&&desired<.2)desired=-a.v/h;
    desired=Clip(desired,a.a-4*h,a.a+4*h);
   }
   a.v=Math.Max(0,a.v+h*desired);
   if(a.ap&&a.merge<0&&a.x>=-140)actual.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",now,a.id,a.l,a.to,a.advice,a.acc,a.next,(a.v-a.v0)/h);
   a.x+=h*(a.v+a.v0)*.5;
  }
 }
 static void Main(string[] args){
  System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
  if(args.Length==1&&args[0]=="test"){Unit();return;}
  foreach(string ev in File.ReadAllLines("delays.csv")){
   var x=ev.Split(',');delays[x[0]+"/"+x[1]]=double.Parse(x[2]);}
   fusion=args.Length>=8;
  string volume=Path.GetFileName(args[2]).Split('_')[0];
  scaleL=volume=="3000"?29.85285:volume=="4000"?30.10445:47.7007;
  scaleW=volume=="3000"?11.784:volume=="4000"?22.1502:148.2348;
  scaleE=(volume=="3000"?2.128:volume=="4000"?.76715:47.55305)/100;
  ranks=new StreamWriter("rank.csv");ranks.WriteLine("t,scheme,owner,target,resource,value,remaining,rank,result");
  rollback=new StreamWriter("rollback.csv");rollback.WriteLine("t,id,ms,expired,fallback,x,v");
  tr=new StreamWriter("gap.csv");tr.WriteLine("t,R,F,P,x,v,lo,hi,geometry,ready,wait,lead,pred,dt");reference=args[6]=="900000";
  if(fusion){send=new BinaryWriter(Console.OpenStandardOutput());receive=new BinaryReader(Console.OpenStandardInput());}
  method=args[7];
  if(method!="TREE"&&method!="MPC"&&method!="FIRST"&&method!="LARGEST")throw new Exception("method");
  sets=new StreamWriter("set.csv");sets.WriteLine("t,id,key,back,front,arrival,gap,base,expected,p");
  choices=new StreamWriter("choices.csv");choices.WriteLine("t,id,planner,n,TREE,MPC,FIRST,LARGEST,selected,back,front,cap,x,ms,tj,mj");
  veto=new StreamWriter("veto.csv");veto.WriteLine("t,id,x,v,allowed");
  actual=new StreamWriter("actual.csv");actual.WriteLine("t,id,lane,target,request,limited,physical,a_real");
  actions=new StreamWriter("requests_log.csv");actions.WriteLine("t,scheme,id,ramp,status,action,from,to");
  signs=new StreamWriter("warnings.csv");signs.WriteLine("t,id,marker,lane,target,v");
  forecast=new StreamWriter("inference.csv");forecast.WriteLine("t,R,F,P,K,Y,L,A");
  options=new StreamWriter("candidates.csv");options.WriteLine("t,id,slot,step,feasible,p,cost");
  loads=new StreamWriter("speeds.csv");loads.WriteLine("t,id,free,advice,actual");
  h=double.Parse(args[3]);until=double.Parse(args[4]);string bits=args[5];
  if(bits.Length!=3||bits.Trim('0','1').Length!=0)throw new ArgumentException("expected three binary switches");
  s1=bits[0]=='1';s2=bits[1]=='1';s3=bits[2]=='1';N=(int)Math.Round(1/h);
  foreach(var line in File.ReadAllLines(args[2])){
   if(!line.StartsWith("3000_")&&!line.StartsWith("4000_")&&!line.StartsWith("5400_")&&!line.StartsWith("480_"))continue;
   var a=new Car(line);a.n=all.Count;all.Add(a.id,a);demand.Add(a);
  }
  for(int i=0;i<7;i++)lane[i]=new List<Car>();
  watch=new StreamWriter("watch.csv");watch.WriteLine("t,id,x,y,v,lane,target");
  dec=new StreamWriter("tree.csv");dec.WriteLine("t,id,F,P,candidates,target,dv,p_y,score,ms,advice,v");
  ctrl=new StreamWriter("commands.csv");ctrl.WriteLine("t,id,reason,origin,target,back,front");
  queue=new StreamWriter("queue.csv");queue.WriteLine("t,main_pending,ramp_pending,ramp_on,terminal_stopped,active");
  events=new StreamWriter("events.csv");events.WriteLine("t,event,id,other,x,y,v,a,lane,value");
  l3=new StreamWriter("l3.csv");l3.WriteLine("t,before,share,J_hold,J_switch,gain,held,freight,pending,sync,after,reason");
  if(until>600)raw=new BinaryWriter(new BufferedStream(File.Create("states.bin"),1048576));
  for(int j=0;j<6;j++)pending[j]=new Queue<Car>();
  try{
   for(n=1;n<=Math.Round(until*N);n++){
    now=(double)n/N;
    for(int z=active.Count-1;z>=0;z--){
     Car a=active[z];
     if(a.x>=(a.l==6?4600:5200)){
      a.end=now;active.RemoveAt(z);if(!a.signaled&&a.pass<0)orphan++;
     }
    }
    foreach(var L in lane)L.Clear();
    foreach(var a in active)Sense(a);
    foreach(var L in lane)L.Sort(cmp);
    Admit();
    if(raw!=null){
     raw.Write(active.Count);
     foreach(Car a in active){raw.Write(a.n);raw.Write((float)a.x);raw.Write((float)a.y);raw.Write((float)a.v);raw.Write((byte)a.l);}
    }
    Audit();
    if(n%(N/5)==0)Control();
    if(n<Math.Round(until*N))Speed();
    if(n%N==0){
     int m=0,r=0,t=0;
     foreach(var a in all.Values)if(a.req<=now&&!a.seen){if(a.ramp)r++;else m++;}
     foreach(var a in lane[0])if(a.x>=150&&a.v<.1)t++;
     queue.WriteLine("{0},{1},{2},{3},{4},{5}",now,m,r,lane[0].Count,t,active.Count);
    }
   }
  }finally{
   if(raw!=null)raw.Close();
   foreach(var w in new StreamWriter[]{events,dec,ctrl,l3,watch,queue,forecast,options,loads,actions,signs,ranks,rollback,tr,sets,choices,veto,actual})w.Close();
  }
  using(var w=new StreamWriter("cars.csv")){
   w.WriteLine("index,id,src,dest,type,request,enter,merge,pass,arrival,exited,lane,stop,wait,changes,min_margin,final_x,source_lane");
   foreach(var a in all.Values)if(a.req<=until)
    w.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12:F4},{13:F4},{14},{15:F6},{16:F4},{17}",a.n,a.id,a.ramp?"R":"M",a.exit?"X":"D",a.type,a.req,a.entered,a.merge,a.pass,a.end,a.signaled?1:0,a.lane,a.stop,a.wait,a.changes,a.min,a.x,a.sourceLane);
  }
  var stat="time,events,stationary,terminal_s,gap,body,illegal,brake,jerk,solid,taper,timeout,collide,teleport,orphan,min_margin,min_gap,peak_ms";
  var values=String.Join(",",new object[]{now,flag,station,endwait*h,close,body,wrong,brake,jerk,strip,taper,timeouts,collide,unseen,orphan,margin,minGap,peak});
  File.WriteAllText("stat.csv",stat+"\n"+values+"\n");Console.Error.WriteLine(stat);Console.Error.WriteLine(values);
 }
}
