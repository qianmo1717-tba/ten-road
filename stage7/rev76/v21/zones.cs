using System;
using System.IO;
using System.Globalization;
using System.Collections.Generic;
class Zones {
 class Record {
  public string id;
  public bool sample;
  public int[] cross=new int[5],slow=new int[5],stop=new int[5],count=new int[5];
  public double[] speed=new double[5];
 }
 static void Main(string[] args){
  System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
  using(var report=new StreamWriter(args[1])){
   report.WriteLine("run_id,id,zone,t_end,slow_s,stop_s,mean_v,ticks");
   foreach(string d in File.ReadAllLines(args[0])){
    var data=File.ReadAllLines(d+"/cars.csv");var cars=new Record[data.Length];
    var uid=Directory.GetParent(d).Name;
    for(int i=1;i<data.Length;i++){
     var z=data[i].Split(',');double a=double.Parse(z[5]);
     if(z[2]=="R"&&z[4]=="AP"&&a>=600&&a<2400)cars[int.Parse(z[0])]=new Record{id=z[1],sample=true};
    }
    byte[] frame=new byte[17*10000];
    using(var reader=new BinaryReader(new BufferedStream(File.OpenRead(d+"/states.bin"),1048576))){
     for(int k=1;k<=30000;k++){
      int n=reader.ReadInt32();
      int length=n*17;
      int pos=0;while(pos<length){int b=reader.Read(frame,pos,length-pos);if(b==0)throw new Exception();pos+=b;}
      if(k<6000)continue;
      for(int i=0;i<length;i+=17){
       var r=cars[BitConverter.ToInt32(frame,i)];if(r==null||r.cross[4]>0)continue;
       double x=BitConverter.ToSingle(frame,i+4),v=BitConverter.ToSingle(frame,i+12);
       int j=x< -280?0:x< -140?1:x< -90?2:x<0?3:4;
       for(int l=0;l<j;l++)if(r.cross[l]==0)r.cross[l]=k;
       if(j==4&&frame[i+16]==1){r.cross[4]=k;continue;}
       if(v<5)r.slow[j]++;if(v<.1)r.stop[j]++;
       r.speed[j]+=v;r.count[j]++;
      }
     }
    }
    foreach(var r in cars)if(r!=null)for(int j=0;j<5;j++){
     if(r.cross[j]==0||r.count[j]==0)throw new Exception(uid+" "+r.id);
     report.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",uid,r.id,j,r.cross[j]*.1,r.slow[j]*.1,r.stop[j]*.1,r.speed[j]/r.count[j],r.count[j]);
    }
    report.Flush();Console.WriteLine(uid);
   }
  }
 }
}
