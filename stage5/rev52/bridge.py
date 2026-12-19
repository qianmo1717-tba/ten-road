"""Read-only conversion from the 4.2 observed frame to a common simulation clock."""
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'rev51'))
from revision import observe
from geometry import lanes, Car, W


def clock(origin, *, frame=None, step=None, tick=None):
    # One unit is 20 ms. Half a frame is not an observation.
    slots = [(frame,2),(step,5),(tick,10)]
    values = [x*d for x,d in slots if x is not None and type(x) is int and x>=0]
    if not origin or len(values)!=1 or sum(x is not None for x,_ in slots)!=1:
        raise ValueError('ambiguous clock')
    n = values[0]
    return dict(origin=origin, units20ms=n, seconds=n/50, frame=n//2 if n%2==0 else None,
                step=n//5 if n%5==0 else None, tick=n//10 if n%10==0 else None)


def elapsed(start, end):
    if start['origin']!=end['origin'] or end['units20ms']<start['units20ms']:
        raise ValueError('different origin or reversed time')
    return (end['units20ms']-start['units20ms'])/50


def frame42(s):
    ref = s['ref']
    origin = [ref['source'],ref.get('scenario'),ref.get('seed'),ref['recordingId'],s['time_origin']]
    stamp = clock(origin,frame=ref['frame'])
    if s['frame_rate']!=25 or stamp['seconds']!=s['t_seconds']:
        raise ValueError('invalid time')
    vehicles = {}
    for r in s['roster']:
        i = r['trackId']
        if (type(i) is not int or i<0 or i in vehicles or r['recordingId']!=ref['recordingId']
                or r['frame']!=ref['frame']):
            raise ValueError('identity')
        if not r.get('laneletIds'):
            raise ValueError('missing actual lane')
        if not all(map(isfinite,[*r['position_m'],*r['velocity_mps'],r['heading_deg'],
                                r['acceleration_mps2'],r['length_m'],r['width_m']])):
            raise ValueError('nonfinite')
        vehicles[i] = {k:r[k] for k in ('trackId','laneletIds','position_m','velocity_mps',
                            'acceleration_mps2','heading_deg','length_m','width_m')}
    if not {ref['ramp_id'],ref['target_id']}<=vehicles.keys():
        raise ValueError('unobserved actor')
    return dict(time=stamp, vehicles=vehicles, target=ref['target_id'], ramp=ref['ramp_id'],
                visibility='frame_only', reference_only=True, response_scope_s=1.,
                allow_execution=False)


def measured(f, seed, step):
    stamp = clock(['simulation','local5',seed,seed,'recording_frame_0'],step=step)
    return dict(time=stamp,source='simulated_measurement',reference_point='center',
                vehicles=[dict(id=i,s=c.x,v=c.v,a=c.a,y=c.y,progress=c.progress,length=c.length,width=c.width,
                          lanes=lanes(c),kind='truck' if c.length>8 else 'car')
                          for i,c in sorted(f.items())],allow_execution=False)


def restore(snapshot):
    if snapshot['source']!='simulated_measurement' or snapshot['reference_point']!='center':
        raise ValueError('wrong coordinate source')
    t = snapshot['time']
    if clock(t['origin'],step=t['step'])!=t or snapshot.get('allow_execution') is not False:
        raise ValueError('inconsistent state clock or permissions')
    f = {}
    for v in snapshot['vehicles']:
        i = v['id']
        c = Car(i,v['s'],v['v'],v['y'],v['length'],v['width'],v['a'],v['progress'])
        if i in f or type(i) is not int or i<0 or not v.get('lanes') or lanes(c)!=v['lanes']:
            raise ValueError('ambiguous identity or occupancy')
        if not all(map(isfinite,c)) or c.v<0 or min(c.width,c.length)<=0:
            raise ValueError('invalid state')
        f[i] = c
    return f
