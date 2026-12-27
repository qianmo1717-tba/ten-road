from pathlib import Path
base=Path('../closing/step.cs').read_text(encoding='utf-8-sig')
probe="""
 static StreamWriter trace=new StreamWriter("l4.csv");
 static double Slack(Car b,Car f){
  if(b==null||f==null)return 999;
  double dv=Math.Max(0,b.v-f.v);
  return Gap(b,f)-Math.Max(StopReserve(b,f)+2.5,Math.Max(Need(b.v,f.v)+1.8+dv*2.6,4.8+b.v*.75+dv*dv/4));
 }
 static void Inspect(Car a){
  if(!a.exit||a.l!=4||a.to>=0||a.x<1200||a.x>=3280||a.req<600||a.req>=2400)return;
  Car b,f;Pair(a,3,out b,out f);
  bool g=arm&&a.Coop((int)now),ask=now-a.last>=1.2&&a.x>=(g?1320+(a.rand%7)*20:1400);
  bool busy=(b!=null&&b.to>=0&&a.x-b.x<85)||(f!=null&&f.to>=0&&f.x-a.x<85);
  double bs=Slack(b,a),fs=Slack(a,f);
  string why=bs<=0&&fs<=0?"both":bs<=0?"rear":fs<=0?"front":!Follow(b,a)||!Follow(a,f)?"IDM":busy?"busy":a.v>27.778||a.v<4.5?"speed":now-a.last<1.2?"cool":"ok";
  trace.WriteLine(String.Join(",",new object[]{a.id,now,a.x,a.v,b==null?"":b.id,f==null?"":f.id,b==null?999:Gap(b,a),f==null?999:Gap(a,f),bs,fs,b==null?0:b.v,f==null?0:f.v,ask?1:0,why,g?1:0,busy?1:0}));
 }
"""
s=base.replace(' static void RouteChoice(Car a){',probe+' static void RouteChoice(Car a){ Inspect(a);').replace('if(raw!=null)raw.Close();','trace.Close();if(raw!=null)raw.Close();')
Path('step.cs').write_text(s,encoding='utf8')
