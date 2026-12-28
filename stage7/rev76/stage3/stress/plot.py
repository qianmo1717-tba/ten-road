"""Compare paired changes, including zero-action negative controls."""
import csv,sys,statistics as st
from pathlib import Path
from html import escape
d=Path(__file__).resolve().parent/'results'
def rows(f):
    with f.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
data=rows(d/'scenarios.csv')
if len(sys.argv)>1:
    root=Path(sys.argv[1])
    paths={x['run_id']:root/x['audit_path'] for x in rows(d/'results.csv')}
    ix={(x['case'],x['seed'],x['strategy']):x for x in rows(d/'runs.csv')}
    def tree(u):return {(x['t'],x['id']):x for x in rows(paths[u]/'tree.csv')}
    with (d/'bias.csv').open('w',encoding='utf8',newline='') as out:
        w=csv.writer(out);w.writerow('case seed arm decisions p_changed choice_changed advice_changed same_states'.split())
        for (c,s,j),x in sorted(ix.items()):
            if c not in ['BIASm2','BIASp2']:continue
            y=ix['BASE',s,j]
            a,b=tree(x['run_id']),tree(y['run_id'])
            assert a.keys()==b.keys() and x['input_hash']==y['input_hash']
            w.writerow([c,s,j,len(a),sum(a[k]['p_y']!=b[k]['p_y'] for k in a),sum((a[k]['target'],a[k]['dv'])!=(b[k]['target'],b[k]['dv']) for k in a),sum(a[k]['advice']!=b[k]['advice'] for k in a),int(x['states']==y['states'])])
names='BASE D3800 D4600 A270 A340 SOLID300 TRUCK30 R240 R720 EXIT05 EXIT20 AV0 AV40 BIASm2 BIASp2 DELAY04 CAP15 DT005 MSG0_0 MSG0_5 MSG0_10 MSG5_0 MSG5_10 MSG10_0 MSG10_5 MSG10_10'.split()
lookup={x['case']:x for x in data}
out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1120" width="960" height="1120" role="img" aria-label="三种子下 S111 相对 S000 的配对差"><rect width="960" height="1120" fill="#f7f9fa"/>']
def label(x,y,text,size=15,anchor='middle',weight=400,color='#183447'):
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(text)}</text>')
label(42,46,'压力试验  /  S111 相对 S000 的变化',26,'start',700)
label(42,76,'主线 5,400 辆/h   ·   每行 3 个开发种子等权平均   ·   蓝色为有利方向，橙色为不利方向',15,'start')
label(42,121,'工况',15,'start',700)
for j,name in enumerate(['入口耗时 s','直行量 辆/h','主线延误 s','错过率 百分点','未决车次','超时次数']):label(240+122*j,121,name,14,'middle',700)
for i,key in enumerate(names):
    r=lookup[key];y=135+i*34
    label(42,y+21,key,15,'start',600)
    for j,k in enumerate(['L','Q','W','E','unresolved','timeouts']):
        f=r[k];x=181+122*j
        val=float(f) if f else 0
        if abs(val)<.005:val=0
        hue=('#047899' if (val<0) != (j==1) else '#d26627') if j<4 else '#53677c'
        alpha=.08+.36*min(1,abs(val)/(4,25,3,4,180,2)[j]) if val else .04
        out.append(f'<rect x="{x}" y="{y}" width="118" height="31" rx="3" fill="{hue}" opacity="{alpha:.3f}"/>')
        label(x+59,y+21,('NA' if not f else str(int(val)) if j>=4 else f'{val:+.2f}' if val else '0.00'),14)
label(42,1051,'前四列为配对差，颜色深浅按各列分别缩放。后两列是两策略合计次数。AV0 无受控入口 AP。',14,'start')
label(42,1081,'错过率按 600 秒内确认错过计算，未决结局会影响方向。仅作开发诊断，不能作为正式验收。',14,'start')
out.append('</svg>')
(d/'heatmap.svg').write_text('\n'.join(out),encoding='utf8')
