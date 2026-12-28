"""Case-specific compile inputs for the B06 paired experiment."""
def generate(s,name,r):
    case=r['case']
    assert case in 'BASE TRUCK30 R240 R720 EXIT05 EXIT20 AV0 AV40 BIASm2 BIASp2 CAP15 DT005 D3800 D4600 A270 A340 SOLID300 DELAY04'.split() or case.startswith('MSG')
    def sub(a,b,n=1):
        nonlocal s
        if s.count(a)!=n:raise ValueError((a,s.count(a)))
        s=s.replace(a,b)
    if name=='VORG':
        q=r['q_ramp']
        if q!='480':sub('!line.StartsWith("480_")',f'!line.StartsWith("{q}_")')
        if case.startswith('MSG'):
            cut=lambda v:str(round(float(v)*2147483648))+'L'
            cov=cut(r['coverage']);acc=cut(r['acceptance'])
            sub('L<1073741824L;', 'L<'+cov+';')
            sub('if(u>=1073741824L)','if(u>='+cov+')')
            sub('L<1073741824L);','L<'+acc+');')
    import re
    off=int(r['D_m'])-4200
    if off:
        # One pass avoids shifting a replacement twice. Keep the 1150 m courtesy distance.
        sites={860,1200,2200,3200,3280,3400,3700,3890,3900,3950,3955,4020,4055,4095,4195,4200,4220,4600,4700,5200}
        s=re.sub(r'\b[0-9]+\b',lambda m:str(int(m[0])+off) if int(m[0]) in sites else m[0],s)
        if name=='VORG':sub('a.x>360&&a.x<1150)',f'a.x>360&&a.x<{1150+off})')
    if case=='SOLID300':
        assert int(r['solid_extra_m'])==300
        sub('a.x0-a.len<4200','a.x0-a.len<4500')
        if name=='VORG':sub('a.x-a.len<=4200','a.x-a.len<=4500')
    ext=int(r['accel_m'])-230
    if ext:
        # Extend pavement, merge feasibility, stopping reserve and taper; keep interaction locations.
        s=re.sub(r'\b(230|320|150)\b',lambda m:str(int(m[0])+ext) if m[0]!='150' else m[0],s)
        s=s.replace('a.x>=150&&',f'a.x>={150+ext}&&')
        if name=='VORG':
            for x in ['>202','<185','left=142','<140','(140-a.x','<196']:
                s=s.replace(x,re.sub('[0-9]+',lambda m:str(int(m[0])+ext),x))
    if case=='DT005' and name=='scan':
        assert float(r['step_s'])==.05
        sub('k*.1','k*.05',2);sub('a.stop+=.1','a.stop+=.05')
        sub('10*(a.u-a.u0)','20*(a.u-a.u0)',2)
    if case=='CAP15':
        assert float(r['downstream_cap_mps'])==15
        if name=='VORG':
            sub('double maxa=a.truck?1:2;', '''if(a.l!=6&&a.to!=6)vmax=Math.Min(vmax,Math.Sqrt(225+2*1.8*Math.Max(0,4194-a.x)));
   double maxa=a.truck?1:2;''')
        else:sub('if(a.u>cap+.001)', 'if(l!=6&&a.x>=4200)cap=Math.Min(cap,15);if(a.u>cap+.001)')
    if case.startswith('BIAS') and name=='VORG':
        bias=int(r['bias_F_m'])
        assert bias in (-2,2)
        # Estimate F only. Its displacement relative to itself is invariant.
        sub('static double Likelihood(',f'const double Bias={bias};\n static double Likelihood(')
        sub('a.H[j,2]-b.H[i,2]','a.H[j,2]-b.H[i,2]-Bias')
        sub('f.H[m,2]-b.H[i,2]','f.H[m,2]-b.H[i,2]-Bias')
        sub('Math.Abs(a.x-b.x-16)','Math.Abs(a.x-b.x-(b==receptive?Bias:0)-16)')
        sub('150:lead.x+lead.v','150:lead.x+(lead==b?Bias:0)+lead.v')
        sub('xm-a.len-back.x-back.v','xm-a.len-back.x-(back==b?Bias:0)-back.v')
        sub('double slack=Gap(b,r)','double slack=Gap(b,r)-Bias')
    if case=='DELAY04' and name=='VORG':
        assert float(r['delay_s'])==.4
        sub('if(status==2)QueueBid(a,b,2,"S3");','if(status==2)Post(a,b,2,"S3");')
        sub('if(offered)QueueBid(a,a,a.l-1,"S1");','if(offered)Post(a,a,a.l-1,"S1");')
        sub('static void QueueBid(Car r,Car b,int to,string s){','''class Pending{public Car r,b;public string scheme;public int to,sendTick;}
 static Queue<Pending> inFlight=new Queue<Pending>();
 static StreamWriter latency;
 static void Post(Car r,Car b,int to,string s){
   inFlight.Enqueue(new Pending{r=r,b=b,to=to,scheme=s,sendTick=n});
 }
 static void Arrivals(){
   while(inFlight.Count>0&&inFlight.Peek().sendTick+2*(N/5)<=n){
     Pending z=inFlight.Dequeue();Car r=z.r,b=z.b;
     bool ok=r.end<0&&b.end<0&&r.to<0&&b.to<0&&z.sendTick+2*(N/5)==n;
     if(z.scheme=="S3"){
       Car back,front;Pair(r,1,out back,out front);
       ok=ok&&r.l==0&&r.x<120&&back==b&&b.l==1&&b.x>r.x-120;
     }else ok=ok&&r.l==z.to+1&&r.x<3890&&now-r.last>=1.2;
     int old=bids.Count;
     if(ok)QueueBid(r,b,z.to,z.scheme);
     if(bids.Count==old)latency.WriteLine("{0},{1},,{2},{3},{4},{5}",(double)z.sendTick/N,now,z.scheme,r.id,b.id,ok?"blocked":"expired");
   }
 }
 static void QueueBid(Car r,Car b,int to,string s){''')
        sub('  Resolve();','  Arrivals();Resolve();')
        sub('   ranks.WriteLine("{0},{1},{2},{3},{4},{5:R}', '''   latency.WriteLine("{0},{1},{2},{3},{4},{5},{6}",Math.Round(now-.4,2),now,outcome=="speed"&&now<until||outcome=="lateral"?now.ToString():"",z.scheme,z.owner.id,a.id,outcome=="speed"&&now==until?"terminal":outcome);
   ranks.WriteLine("{0},{1},{2},{3},{4},{5:R}''')
        sub('  rollback=new StreamWriter("rollback.csv")','  latency=new StreamWriter("latency.csv");latency.WriteLine("send,receive,issue,scheme,owner,target,outcome");\n  rollback=new StreamWriter("rollback.csv")')
        sub('   foreach(var w in new StreamWriter[]','   foreach(var z in inFlight)latency.WriteLine("{0},,,{1},{2},{3},terminal",(double)z.sendTick/N,z.scheme,z.r.id,z.b.id);latency.Close();\n   foreach(var w in new StreamWriter[]')
    return s
