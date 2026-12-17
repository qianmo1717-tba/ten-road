"""Online, causal snapshot interface. s is longitudinal front position, y is SUMO lateral coordinate."""
from typing import NamedTuple
class Car(NamedTuple):
    id:str
    s:float
    y:float
    lane:int
    length:float
    width:float
    speed:float
    a:float
    occ:tuple
def occupancy(y,width,lane):
    # Straight-axis rectangle, no yaw. Main lane 1 shares a boundary at -18.75 with ramp.
    lo=-22.5+3.75*lane
    if lane>0 and y-width/2<lo:return (lane-1,lane)
    if lane<5 and y+width/2>lo+3.75:return (lane,lane+1)
    return (lane,)
def pair(e,vehicles,lane):
    front=rear=None
    for v in vehicles:
        if v.id==e.id or lane not in v.occ:continue
        # sort by front bumper, explicitly mark overlap via signed clearance
        if v.s>=e.s:
            if front is None or v.s<front.s:front=v
        elif rear is None or v.s>rear.s:rear=v
    return (front.id if front else '',rear.id if rear else '',
            round(front.s-front.length-e.s,3) if front else '',
            round(e.s-e.length-rear.s,3) if rear else '')
class Observer:
    def __init__(self):
        self.last={};self.head='';self.old={};self.cutting=set()
    def step(self,t,cars):
        new={v.id:v for v in cars}
        pending=[v for v in cars if v.id.startswith('R') and 0 in v.occ]
        head=max(pending,key=lambda z:z.s).id if pending else ''
        exchange=(t,self.head,head) if head!=self.head else ()
        self.head=head
        for v in cars:
            p=self.old.get(v.id)
            if p and p.lane==2 and v.y<p.y-.02:self.cutting.add(v.id)
            if v.y<=-16.86 or v.y>=-13.13:self.cutting.discard(v.id)
        self.cutting.intersection_update(new)
        out=[]
        for e in pending:
            f,r,g,h=pair(e,cars,1)
            b,c,i,j=pair(e,cars,2)
            prior=self.last.get(e.id)
            oldf,oldr,ob,oc=prior or ('','','','')
            lower=new[oldr].s if oldr in new else float('-inf')
            upper=new[oldf].s if oldf in new else float('inf')
            candidates=sorted(x for x in self.cutting if lower<new[x].s<upper or x in (f,r))
            flag=[]
            if not prior:flag.append('init')
            else:
                if oldf in new and new[oldf].s<e.s:flag.append('reversed')
                if (oldf,oldr)!=(f,r):flag.append('reselect')
                if (ob,oc)!=(b,c):flag.append('adjacent')
                if any(x in candidates and x not in (oldf,oldr) for x in (f,r)):flag.append('cut_in')
            self.last[e.id]=(f,r,b,c)
            out.append([t,e.id,head,round(e.s,3),'+'.join(map(str,e.occ)),f,r,g,h,b,c,i,j,','.join(candidates),oldf,oldr,ob,oc,'+'.join(flag)])
        self.old=new
        return out,exchange
HEAD='t ego head s occupied front rear gapF gapR adjF adjR adjGapF adjGapR competitors oldF oldR oldAdjF oldAdjR event'
