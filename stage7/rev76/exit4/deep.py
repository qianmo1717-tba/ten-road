from batch import *
p=Path("check.cs")
s=p.read_text().replace('path+"/sweep.csv"','path+"/extra.csv"').replace('path+"/nose.csv"','path+"/extra_nose.csv"')
s=s.replace('int frames=0','int fast=0,tail=0;var f2=new StreamWriter(path+"/stress.csv");f2.WriteLine("t,back,front,x,u,v,gap,delta");int frames=0').replace('if(d<2+a.u*a.u/(2*a.b)-b.u*b.u/(2*b.b))stopRisk++;','''double dif=d-2-a.u*a.u/(2*a.b)+b.u*b.u/(2*b.b);
       if(dif<0){stopRisk++;f2.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7}",k*.1,a.id,b.id,a.x,a.u,b.u,d,dif);}''')
s=s.replace('if(a.exit &&','''double cap=(l==0&&a.x<0||l==6&&a.x>=4200)?60/3.6:a.truck?25:l==4||l==5?120/3.6:100/3.6;
      if(a.u>cap+.001)fast++;
      if(a.id[0]=='R'&&a.x>=230&&a.x<320&&a.y-a.w*.5<0)tail++;
      if(a.exit &&''')
s=s.replace('File.WriteAllText(path+"/extra.csv","frames','f2.Close();File.WriteAllText(path+"/extra.csv","overspeed,ramp_outside_230,frames').replace('new object[]{frames','new object[]{fast,tail,frames')
Path('deep.cs').write_text(s)
subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/warn:0','/o+','/platform:x64','/out:model/deep.exe','deep.cs'],check=True)
def scan(r):
 d=Path(sys.argv[1])/r['run_id']/'attempt_01'
 subprocess.run(['model/deep.exe',str(d)],check=True)
with cf.ThreadPoolExecutor(max_workers=5) as ex:list(ex.map(scan,runs))
