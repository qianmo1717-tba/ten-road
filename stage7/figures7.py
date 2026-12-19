"""Small vector figures from the archived data, no external resources."""
import csv,sys
from pathlib import Path

dest=Path(sys.argv[1])
def rows(file):
    with (dest/(file+'.csv')).open() as f: return list(csv.DictReader(f))
def fig(file,title,subtitle,lines,lo,hi,step,unit):
    w,h=880,475
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
       '<rect width="100%" height="100%" fill="#fafaf7"/><g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
    def label(x,y,t,size=14,c='#26354a',anchor='start'):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{c}">{t}</text>')
    label(35,42,title,24)
    label(35,73,subtitle,15)
    scale=lambda y:round(375-246*(y-lo)/(hi-lo),2)
    for i in range(int((hi-lo)/step)+1):
        a=lo+i*step
        y=scale(a)
        label(85,y+5,f'{a:g}',14,anchor='end')
        out.append(f'<path d="M96 {y} H835" stroke="#dadedf"/>')
    for j,(name,series) in enumerate(lines):
        color=['#116b69','#c45430','#5664a2','#977122'][j]
        label(100+183*j,110,name,15,color)
        coords=[]
        for i,(a,b) in enumerate(series):
            x=102+720*i/(len(series)-1)
            y=scale(b)
            coords.append(f'{x},{y}')
            if not j:label(x,401,a,14,anchor='middle')
            if len(series)<10 or i%2==0:
                out.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')
        out.append(f'<polyline points="{" ".join(coords)}" stroke="{color}" stroke-width="2.5" fill="none"/>')
    label(35,448,unit,14)
    out.append('</g></svg>')
    (dest/file).write_bytes(('\n'.join(out)+'\n').encode())
fig('capacity.svg','主路需求增至 6,500 辆/小时后，总放行趋于平缓',
    '确定性开发组 DET0 · 横轴为主路需求，纵轴为含匝道的下游总流率，单位均为辆/小时',
    [(s,[(x['demand'],int(x['flow'])) for x in rows('scan') if x['seed']==s]) for s in ('61101','61102')],
    3000,7000,1000,'匝道需求固定为 480 辆/小时。点间连线仅用于辨读，两个开发种子不足以确定路网容量。')
fig('preference.svg','让行概率随偏好角的变化取决于可行条件',
    '固定状态与动作 · 横轴为模型偏好角（度），纵轴为纵向让行预测概率',
    [(s,[(x['degrees'],float(x['Y'])) for x in rows('curves') if x['scene']=='free'
        and x['own']=='1.0' and x['other']==k]) for k,s in [('0.5','对方代价 × 0.5'),('1.0','基准代价'),('2.0','对方代价 × 2')]]
    +[('受约束跟驰',[(x['degrees'],float(x['Y'])) for x in rows('curves') if x['scene']=='forced'
        and x['own']==x['other']=='1.0'])],0,1,.25,'前三条曲线使用同一自由快照。受约束快照仅允许跟驰，任何角度下的让行概率都为零。')
