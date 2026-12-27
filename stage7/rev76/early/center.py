"""A03 supplemental: keep 230m boundary, start L3/L4 change veto early, align vehicles in their lane."""
import road,repair,native,swept,sys
import xml.etree.ElementTree as ET
def test(dt):
 name='slcenter'+('10' if dt==.1 else '05')
 road.edges.update(M=(320,3250,range(1,6)),S=(3250,3955,range(1,6)))
 repair.configure(name)
 original=native.routes
 def new(rows,path):
  original(rows,path);xml=ET.parse(path)
  for v in xml.findall('vType'):
   v.set('lcSublane','1');v.set('latAlignment','center');v.set('lcSpeedGain','0');v.set('lcKeepRight','0')
  xml.write(path,encoding='utf-8')
 native.routes=new
 tag=name+'_3000_760101_480_300'
 native.run(3000,760101,480,tag,300,dt)
 swept.inspect(tag,dt)
if __name__=='__main__':test(float(sys.argv[1]))
