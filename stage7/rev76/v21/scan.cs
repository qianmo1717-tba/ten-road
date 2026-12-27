// Independent swept-footprint audit, 0.1 s archived SUMO samples. 
using System;
using System.IO;
using System.Globalization;
using System.Collections.Generic;
class Scan {
 class V {
  public int last=-1; public double x,y,u,w,len,b,x0,y0,u0,stop,peak;
  public string id;public bool truck,exit;public double cross=-1;
 }
 static int cmp(V a,V b){return a.x.CompareTo(b.x);}
 static double[] center={-1.75,1.875,5.625,9.375,13.625,17.375};
 static void Main(string[] args){
  System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
  foreach(string path in args){
   var data=File.ReadAllLines(path+"/cars.csv");var v=new V[10000];
   for(int i=1;i<data.Length;i++){
    var z=data[i].Split(',');bool t=z[4][1]=='T';
    v[int.Parse(z[0])]=new V{id=z[1],w=t?2.5:1.8,len=t?16.5:4.8,b=t?2.5:3.5,truck=t,exit=z[3]=="X"};
   }
   List<V>[] lanes=new List<V>[6];for(int j=0;j<6;j++)lanes[j]=new List<V>();
   int fast=0,tail=0;var f2=new StreamWriter(path+"/stress.csv");f2.WriteLine("t,back,front,x,u,v,gap,delta");int frames=0,samples=0,stat=0,br=0,ac=0,gap=0,overlap=0,strip=0,taper=0,stopRisk=0,checks=0,wrong=0;
   double min=1000,dwell=0;string who="",ids="";
   using(var f=new BinaryReader(new BufferedStream(File.OpenRead(path+"/states.bin"),1048576))){
    for(int k=1;k<=int.Parse(File.ReadAllText(path+"/frames.txt"));k++){
     int count=f.ReadInt32();frames++;samples+=count;
     foreach(var lane in lanes)lane.Clear();
     for(int i=0;i<count;i++){
      V a=v[f.ReadInt32()];a.x0=a.x;a.y0=a.y;a.u0=a.u;
      a.x=f.ReadSingle();a.y=f.ReadSingle();a.u=f.ReadSingle();int l=f.ReadByte();
      if(a.last<0){a.x0=a.x;a.y0=a.y;a.u0=a.u;}else if(a.last!=k-1)throw new Exception("track missing");
      a.last=k;
      double cap=(l==0&&a.x<0||l==6&&a.x>=4200)?60/3.6:a.truck?25:l==4||l==5?120/3.6:100/3.6;
      if(a.u>cap+.001)fast++;
      if(a.id[0]=='R'&&a.x>=230&&a.x<320&&a.y-a.w*.5<0)tail++;
      if(a.exit && a.cross<0&&a.x>4200)a.cross=k*.1;
      if(Math.Min(a.u0,a.u)<.01 && Math.Abs(a.y0-a.y)>.001)stat++;
      if(10*(a.u-a.u0)<-a.b-.001)br++;
      if(10*(a.u-a.u0)>(a.truck?1:2)+.001)ac++;
      if(a.id[0]=='R'&&a.x>=150&&a.x<320&&a.y<a.w*.5&&a.u<.1){
       a.stop+=.1;if(a.stop>dwell){dwell=a.stop;who=a.id;}
      }else a.stop=0;
      double low=Math.Min(a.y,a.y0)-a.w*.5,high=Math.Max(a.y,a.y0)+a.w*.5;
      if(a.x>=3400&&a.x0-a.len<4200&&low<11.75&&high>11.25)strip++;
      if(a.x>=0&&a.x<320&&low+3.5*Math.Min(1,(320-a.x)/90)<-.001)taper++;
      if(a.x>=3900&&a.x<4200&&low+3.5*Math.Max(0,Math.Min(1,(a.x0-a.len-3955)/100))<-.001)taper++;
      for(int j=0;j<6;j++){
       double half=j==0?1.75:1.875;
       if(high>center[j]-half && low<center[j]+half)lanes[j].Add(a);
      }
     }
     foreach(var lane in lanes){
      lane.Sort(cmp);
      for(int j=1;j<lane.Count;j++){
       V a=lane[j-1],b=lane[j];checks++;
       double d=Math.Min(b.x-a.x,b.x0-a.x0)-b.len;
       double m=d-.01-2-.36*Math.Max(a.u0,a.u)-1.2*Math.Max(0,Math.Max(a.u-b.u,a.u0-b.u0));
       if(m<min){min=m;ids=a.id+"/"+b.id+"@"+k;}
       if(m<0)gap++;
       if(a.x0>b.x0+.001)wrong++;
       if(d<0&&Math.Max(a.y-b.y,a.y0-b.y0)>=-(a.w+b.w)/2&&Math.Min(a.y-b.y,a.y0-b.y0)<=(a.w+b.w)/2)overlap++;
       // Sensitivity indicator only: simultaneous braking at the comfort bound for both.
       double dif=d-2-a.u*a.u/(2*a.b)+b.u*b.u/(2*b.b);
       if(dif<0){stopRisk++;f2.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",k*.1,a.id,b.id,a.x,a.u,b.u,d,dif);}
      }
     }
    }
    if(f.BaseStream.Position!=f.BaseStream.Length)throw new Exception("extra frames");
   }
   using(var file=new StreamWriter(path+"/extra_nose.csv")){
    file.WriteLine("id,t");foreach(var a in v)if(a!=null&&a.exit)file.WriteLine(a.id+","+a.cross);
   }
   f2.Close();File.WriteAllText(path+"/extra.csv","overspeed,ramp_outside_230,frames,samples,checks,stationary,brake,accel,gap,overlap,order,strip,taper,min_margin,pair_step,max_stop_s,id,stress_frames\n"+String.Join(",",new object[]{fast,tail,frames,samples,checks,stat,br,ac,gap,overlap,wrong,strip,taper,min,ids,dwell,who,stopRisk})+"\n");
   Console.WriteLine(path+" "+min+" "+gap+" "+ac+" "+dwell);
  }
 }
}
