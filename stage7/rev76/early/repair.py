"""Test a conservative taper treatment and ordinary background co-operation using identical demand."""
import road,native,sys,inspect
from pathlib import Path
import xml.etree.ElementTree as E
def configure(name):
 folder=Path('network_'+name);folder.mkdir(exist_ok=True);road.net=native.net=folder
 road.edges['T']=(230,320,range(1,6))
 road.build()
 original=road.routes
 def new(a,path):
  original(a,path)
  doc=E.parse(path)
  for v in doc.findall('vType'):
   if name not in ('buffer',):
    v.set('lcCooperative','1')
   if name in ('anticipate','guard'):
    v.set('lcStrategic','3')
    v.set('lcSpeedGain','1')
   if name=='guard':
    v.set('minGap','2.5')
   if name.startswith('sl'):
    v.set('laneChangeModel','SL2015');v.set('lcSublane','0')
    v.set('lcStrategic','2');v.set('maxSpeedLat','1.8');v.set('lcAccelLat','1.6')
    v.set('minGap','3');v.set('lcMaxSpeedLatStanding','0')
  doc.write(path,encoding='utf-8')
 native.routes=road.routes=new
if __name__=='__main__':
 name=sys.argv[1];configure(name)
 native.run(int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),name+'_'+sys.argv[2]+'_'+sys.argv[3]+'_'+sys.argv[4]+'_'+sys.argv[5],int(sys.argv[5]),float(sys.argv[6]) if len(sys.argv)>6 else None)
