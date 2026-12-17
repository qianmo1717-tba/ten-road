"""Plot the recorded coordinates directly from the release archive."""
import csv
import io
import zipfile
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

FOLDER=Path(__file__).resolve().parents[1]/'results'/'v53'
NAVY,TEAL,RUST='#17344a','#007d71','#b4462a'

def build():
    chart=Element('svg',xmlns='http://www.w3.org/2000/svg',viewBox='0 0 1050 535',
        width='1050',height='535',**{'font-family':'Microsoft YaHei, Noto Sans CJK SC, sans-serif'})
    def item(tag,**attrs):
        return SubElement(chart,tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})
    def label(x,y,msg,size=15,fill=NAVY,anchor='start',weight=400):
        item('text',x=x,y=y,fill=fill,font_size=size,text_anchor=anchor,font_weight=weight).text=msg
    def line(x,y,xx,yy,color):
        item('line',x1=x,y1=y,x2=xx,y2=yy,stroke=color)
    def X(pos):return 100+float(pos)*900/270
    def Y(y):return 188-(float(y)+18.75)*31
    def V(speed):return 434-float(speed)*5.5
    item('rect',width=1050,height=535,fill='white')
    label(36,41,'同一辆人驾货车在何处跨线？',24,weight=700)
    label(36,71,'压力工况 51109  /  R0035  /  仅调整该车的决策更新间隔',15)
    for x,a,c in [(615,'原设定 0.6 s',RUST),(810,'单车试验 0.2 s',TEAL)]:
        item('rect',x=x,y=54,width=24,height=5,fill=c)
        label(x+32,62,a,16,c)
    item('rect',x=100,y=96,width=900,height=184,fill='#f2f6f8')
    item('rect',x=900,y=96,width=100,height=184,fill='#faeadc')
    label(950,117,'末 30 m',14,RUST,'middle')
    for p in range(0,271,30):
        line(X(p),294,X(p),434,'#e2e8ed')
        label(X(p),458,str(p),14,anchor='middle')
    for val in (0,10,20):
        line(100,V(val),1000,V(val),'#ccd7df')
        label(85,V(val)+5,str(val),14,anchor='end')
    label(100,303,'纵向速度（m/s）',14)
    label(85,Y(-16.88)+5,'L1',16,anchor='end')
    label(85,Y(-20.62)+5,'L0',16,anchor='end')
    label(85,193,'分界',14,anchor='end')
    item('line',x1=100,y1=188,x2=1000,y2=188,stroke='#748593',stroke_dasharray='9 6')
    with zipfile.ZipFile(FOLDER/'events.zip') as z:
        for a,color in [('reference',RUST),('probe',TEAL)]:
            rows=list(csv.DictReader(io.StringIO(z.read(f'traces/{a}_R0035.csv').decode('utf-8-sig'))))
            for field,scale in [('y',Y),('speed',V)]:
                points=' '.join(f"{X(r['pos']):.2f},{scale(r[field]):.2f}" for r in rows)
                item('polyline',points=points,fill='none',stroke=color,stroke_width=3.4,stroke_linejoin='round')
    label(305,171,'约 55 m 处跨线，速度 18.97 m/s',16,TEAL,weight=600)
    label(980,219,'末端静止跨线，速度 0 m/s',16,RUST,'end',600)
    label(550,486,'加速车道纵向位置（m）',16,anchor='middle')
    label(36,518,'上图按横向中心坐标绘制，横纵比例不同。两图均使用 A 段逐帧数据，跨线标签取自 SUMO 换道记录。',14)
    ElementTree(chart).write(FOLDER/'R0035.svg',encoding='utf-8',xml_declaration=True)

if __name__=='__main__':build()
