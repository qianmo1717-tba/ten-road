"""Sensitivity experiments. Use cloned types to isolate vehicle groups."""
import copy
import xml.etree.ElementTree as ET

def modify(d,arm):
    if arm not in ('early','bound','joint','space'):
        raise ValueError(arm)
    file=d/'flow.rou.xml'
    flow=ET.parse(file)
    for v in flow.findall('vType'):
        clone=copy.deepcopy(v)
        clone.set('id','R_'+v.get('id'))
        if arm in ('early','joint'):
            clone.set('lcStrategic','3')
        if arm in ('bound','joint'):
            clone.set('lcMaxSpeedLatStanding','0')
            clone.set('lcMaxSpeedLatFactor','0.25')
        flow.getroot().insert(0,clone)
    for v in flow.findall("vehicle[@route='R']"):
        v.set('type','R_'+v.get('type'))
    if arm=='space':
        for v in list(flow.findall('vType')):
            if v.get('id').startswith('R_'):continue
            clone=copy.deepcopy(v)
            clone.set('id','M_'+v.get('id'))
            clone.set('lcKeepRight','0')
            flow.getroot().insert(0,clone)
        for v in flow.findall("vehicle[@route='M']"):
            v.set('type','M_'+v.get('type'))
    flow.write(file,encoding='utf8')
