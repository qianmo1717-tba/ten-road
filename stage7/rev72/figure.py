"""Generate the stage 8 preliminary figure from the paired results."""
from pathlib import Path
import csv,sys
ROOT=Path(__file__).resolve().parent/'results'

def build(dst):
    with (ROOT/'effects.csv').open() as f:
        data={(r['left'],r['right']):r for r in csv.DictReader(f) if r['group']=='new'}
    rows=[('主动 − 被动','post','passive'),('固定目标车运动的主动 − 被动','post_replay','passive'),
          ('开放响应 − 固定目标车运动','post','post_replay'),('在线更新 − 固定先验','post','fixed'),
          ('主动 − 运动外推','post','geo')]
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="510" viewBox="0 0 1060 510">',
         '<title>样本内配对完成率差与初态重抽样区间</title>',
         '<rect width="1060" height="510" fill="#ffffff"/>',
         '<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="#162e44">']
    def label(x,y,t,size=17,color='#162e44',anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{t}</text>')
    def line(x,y,a,b,color,w=1):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{color}" stroke-width="{w}"/>')
    label(35,45,'主动接近的完成率增益主要保留在固定运动回放中',26)
    label(35,80,'局部合成开发组  ·  同一批 1,024 个初态  ·  完成率差及描述性 95% 区间（百分点）',17,'#516273')
    scale=lambda v:355+18*v
    for v in [0,5,10,15,20]:
        x=scale(v)
        line(x,118,x,391,'#75859a' if v==0 else '#e4ebf1',1.5)
        label(x,412,v,15,'#516273','middle')
    for i,(title,a,b) in enumerate(rows):
        r=data[a,b]
        y=145+55*i
        v,l,h=[100*float(r[k]) for k in ('delta','lo','hi')]
        c='#087569' if l>0 else '#a54a17'
        label(35,y+6,title)
        line(scale(l),y,scale(h),y,c,4)
        for t in {l,h}: line(scale(t),y-6,scale(t),y+6,c,2)
        svg.append(f'<circle cx="{scale(v)}" cy="{y}" r="6" fill="{c}"/>')
        label(812,y+6,f'{v:+.2f}  [{l:.2f}, {h:.2f}]' if l!=h else '0.00   无完成差异',17,c)
    label(35,456,'每行是一次单独比较。固定运动回放把目标车前两秒轨迹设为被动组记录，匝道车仍重规划。',16,'#516273')
    label(35,484,'区间来自按初态配对重抽样 10,000 次。无分歧不证明等效。结果不能外推为真实驾驶人因果效应。',16,'#516273')
    svg.append('</g></svg>')
    dst.write_text('\n'.join(svg)+'\n',encoding='utf8',newline='\n')

if __name__=='__main__': build(Path(sys.argv[1]))
