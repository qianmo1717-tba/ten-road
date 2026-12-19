// Synchronous local libsumo adapter. No TCP service, no position overrides.
using System;
using System.Text;
using System.Globalization;
using Eclipse.Sumo.Libsumo;

class Bridge {
    static int Main(string[] args) {
        try { Run(args); return 0; } catch(Exception ex) {
            for (var e=ex; e!=null; e=e.InnerException) {
                Console.Error.WriteLine(e.GetType().FullName);
                Console.Error.WriteLine(e.Message);
            }
            return 1;
        }
    }
    static void Run(string[] args) {
        System.Threading.Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        using (var cmd = new StringVector()) {
            cmd.Add("sumo");
            cmd.Add("-c");
            cmd.Add("run.sumocfg");
            Simulation.start(cmd);
        }
        try {
            for (int n=1; n<=int.Parse(args[0]); ++n) {
                var timer=System.Diagnostics.Stopwatch.StartNew();
                Simulation.step();
                timer.Stop();
                Console.WriteLine("~"+timer.Elapsed.TotalMilliseconds.ToString("R"));
                var line = new StringBuilder("@"+n);
                using (var ids=Vehicle.getIDList()) {
                    foreach (string i in ids) {
                        if (i[0]=='B') continue;
                        string lane=Vehicle.getLaneID(i);
                        double pos=Vehicle.getLanePosition(i);
                        if (lane[0]=='K' || (lane[0]=='D' && pos>100)
                            || (lane[0]=='U' && pos<600) || Vehicle.getLaneIndex(i)>3) continue;
                        using (var position=Vehicle.getPosition(i)) line.AppendFormat("|{0},{1},{2:R},{3:R},{4:R},{5:R}", i,lane,pos,
                            Vehicle.getSpeed(i),Vehicle.getAcceleration(i),position.y);
                    }
                }
                Console.WriteLine(line);
                string input=Console.ReadLine();
                if (input==null) break;
                foreach (var msg in input.Split(new char[]{'|'},StringSplitOptions.RemoveEmptyEntries)) {
                    string[] a=msg.Split(',');
                    if (a[0][0]!='R') throw new ArgumentException("ramp only");
                    var speed="ok";
                    var lane="none";
                    try { Vehicle.setSpeed(a[0],double.Parse(a[1])); }
                    catch(Exception e) { speed=e.GetType().Name; }
                    if (a[2]=="1") {
                        try { Vehicle.changeLane(a[0],1,0.2); lane="ok"; }
                        catch(Exception e) { lane=e.GetType().Name; }
                    }
                    Console.WriteLine("!"+a[0]+","+speed+","+lane+","+Vehicle.getSpeedMode(a[0])+","+Vehicle.getLaneChangeMode(a[0]));
                }
            }
        } finally { Simulation.close(); }
    }
}
