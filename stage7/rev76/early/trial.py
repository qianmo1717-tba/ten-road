"""Independent A03 geometry guard, active safety threshold unchanged."""
import road,repair,native,swept,sys
import xml.etree.ElementTree as ET
def trial(dt):
 name='slzone'+('10' if dt==.1 else '05')
 # Start protecting crossers 150 m upstream and clear the rear before reopening.
 road.edges.update(M=(320,3250,range(1,6)),S=(3250,3955,range(1,6)),A=(0,242,range(6)),T=(242,320,range(1,6)))
 repair.configure(name)
 road.edges['T']=(242,320,range(1,6))
 road.build()
 other=native.routes
 def route(rows,path):
  other(rows,path)
  xml=ET.parse(path)
  for v in xml.findall('vType'):
   v.set('lcSpeedGain','1');v.set('lcStrategic','3');v.set('lcKeepRight','0')
  xml.write(path,encoding='utf-8')
 native.routes=route
 tag=name+'_3000_760101_480_300'
 native.run(3000,760101,480,tag,300,dt)
 swept.inspect(tag,dt)
if __name__=='__main__':trial(float(sys.argv[1]))
