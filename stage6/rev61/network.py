"""Two five-lane carriageways. Keep V5.3 step geometry and traffic on the study side."""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
import hashlib
from guard import HERE

sys.path.insert(0,str(HERE.parents[1]/'study'))
import v53


def prepare(folder,label,seed):
    # Redirect only this process's new V5.3 work files. Never modify archived runs.
    folder.mkdir(parents=True,exist_ok=False)
    v53.WORK=folder.resolve()
    key=f'{label}_N_{seed}'
    d=v53.setup('step',key)
    net=ET.parse(d/'road.net.xml')
    root=net.getroot()
    loc=root.find('location')
    for k in ('convBoundary','origBoundary'):
        loc.set(k,'0.00,-18.75,2110.00,18.75')
    # Median-separated reverse route. No opposing ramp in this development test.
    edge=ET.Element('edge',id='B',attrib={'from':'bu','to':'bo','priority':'-1','length':'2110.00'})
    for i,ln in enumerate(net.findall("edge[@id='U']/lane")):
        y=16.875-i*3.75
        ET.SubElement(edge,'lane',dict(ln.attrib,id=f'B_{i}',length='2110.00',
                                     shape=f'2110.00,{y} 0.00,{y}'))
    assert len(edge)==5 and len(net.findall("edge[@id='A']/lane"))==6
    root.insert(1,edge)
    for name,x,inc in [('bu',2110,''),('bo',0,'B_0 B_1 B_2 B_3 B_4')]:
        root.insert(list(root).index(root.find('connection')),ET.Element('junction',
            id=name,type='dead_end',x=str(x),y='0',incLanes=inc,intLanes='',
            shape=f'{x},0 {x},18.75'))
    net.write(d/'road.net.xml',encoding='utf8')
    flow=ET.parse(d/'flow.rou.xml')
    root=flow.getroot()
    vehicles=flow.findall('vehicle')
    for v in vehicles:
        root.remove(v)
    ET.SubElement(root,'route',id='B',edges='B')
    for r in v53.sequence(f'{label}_N_{seed+200000}'):
        if r['source']=='M':
            vehicles.append(ET.Element('vehicle',id='B'+r['id'][1:],type='M_'+r['type'],
                    route='B',depart=r['due'],departLane='free',departSpeed='max'))
    root.extend(sorted(vehicles,key=lambda v:(float(v.get('depart')),v.get('id'))))
    flow.write(d/'flow.rou.xml',encoding='utf8')
    assert len(vehicles)==len(set(v.get('id') for v in vehicles))
    return d


def inputs(d):
    return {n:hashlib.sha256((d/n).read_bytes()).hexdigest()
            for n in ('run.sumocfg','road.net.xml','flow.rou.xml','det.add.xml','demand.csv')}


def read_types(d):
    tree=ET.parse(d/'flow.rou.xml')
    types={v.get('id'):(float(v.get('length')),float(v.get('width'))) for v in tree.findall('vType')}
    return {v.get('id'):(v.get('type'),*types[v.get('type')],float(v.get('depart')))
            for v in tree.findall('vehicle')}
