using System;
using System.IO;
using System.Collections.Generic;
using System.Globalization;
class Replay{
 static void Main(string[] args){
 System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
 foreach(string path in args){
  var cars=File.ReadAllLines(path+"/cars.csv");var index=new Dictionary<string,int>();
  var v=new double[cars.Length];var prev=new double[cars.Length];var lane=new int[cars.Length];var last=new int[cars.Length];
  for(int i=1;i<cars.Length;i++){var x=cars[i].Split(',');index.Add(x[1],int.Parse(x[0]));}
  var jobs=new List<string[]>[30002];for(int i=0;i<jobs.Length;i++)jobs[i]=new List<string[]>();
  foreach(string row in File.ReadAllLines(path+"/commands.csv")){
   if(row.StartsWith("t,"))continue;var x=row.Split(',');if(x[2]=="S1"||x[2]=="S3")jobs[(int)Math.Round(double.Parse(x[0])*10)+30].Add(x);
  }
  foreach(string row in File.ReadAllLines(path+"/speeds.csv")){
   if(row.StartsWith("t,"))continue;var x=row.Split(',');jobs[(int)Math.Round(double.Parse(x[0])*10)+1].Add(x);
  }
  using(var w=new StreamWriter(path+"/confirm.csv"))
  using(var f=new BinaryReader(new BufferedStream(File.OpenRead(path+"/states.bin"),1048576))){
    w.WriteLine("t,id,method,seen,actual,target,binding");
    for(int k=1;k<=30000;k++){
      int count=f.ReadInt32();
      for(int j=0;j<count;j++){
       int a=f.ReadInt32();f.ReadSingle();f.ReadSingle();prev[a]=v[a];v[a]=f.ReadSingle();lane[a]=f.ReadByte();last[a]=k;
      }
      foreach(var x in jobs[k]){
       int a=index[x[1]];bool ch=x.Length==7;double m=ch?lane[a]:10*(v[a]-prev[a]);double target=double.Parse(x[4]);
       bool ok=last[a]==k&&Math.Abs(m-target)<.0001;
       w.WriteLine("{0},{1},{2},{3},{4},{5},{6}",x[0],x[1],ch?x[2]:"speed",ok?1:0,m,target,ok&&(ch||double.Parse(x[2])>m+.0001)?1:0);
      }
    }
  }
 }
 }
}
