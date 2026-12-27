from pathlib import Path
import markdown,base64,zipfile,hashlib,csv,shutil,json
from launch import read,sha
dest=Path('../outputs')
p=Path('02_策略与控制对照.md')
md=p.read_text(encoding='utf8').replace('；','。').replace('按结果好坏挑选尝试。','按结果好坏挑选尝试。\n\n**截止时点复核。** 1,736 条未决中，1,415 条在各自 600 秒截止后过鼻端，315 条至 3,000 秒仍在网内，6 条仍待入网。按 B01 和 B02 分别为 875 / 144 / 0 和 540 / 171 / 6。证据表保留未决车的逐车结局与原截止前最近帧，以及四次超时周围的状态。').replace('未运行的','未运行的')
p.write_text(md,encoding='utf8')
html=markdown.markdown(md,extensions=['tables'])
for img in Path('tables').glob('*.png'):
 html=html.replace(img.as_posix(),'data:image/png;base64,'+base64.b64encode(img.read_bytes()).decode())
assert html.count('<img')==html.count('data:image/png;base64,')==4 and html.count('<table>')==7
html='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>十车道 · 第二阶段实验报告</title><style>
body{margin:0 auto;padding:3vw 4vw 8vw;max-width:1140px;color:#203748;font:16px/1.85 "Microsoft YaHei","PingFang SC",sans-serif}h1{font-size:clamp(24px,3.2vw,34px);color:#123859;border-top:6px solid #087970;padding-top:22px}h2{border-bottom:2px solid #9ecbc5;padding:8px 0;color:#106760;font-size:22px;margin-top:38px}strong{color:#123859}table{width:100%;font-size:14px;line-height:1.55;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:9px 8px;text-align:left;border-bottom:1px solid #d6e1e7}th{background:#173d57;color:white}tr:nth-child(even){background:#f0f7f8}img{width:100%;height:auto;display:block}li{margin:.7em 0}body>p:nth-of-type(2){padding:18px 22px;background:#edf6f5;border-left:4px solid #087970}div{overflow:auto}@media print{body{padding:0;font-size:10pt}table{font-size:8pt}h2{break-after:avoid}img,tr{break-inside:avoid}div{overflow:visible}}
</style></head><body>'''+html.replace('<table>','<div><table>').replace('</table>','</table></div>')+'</body></html>'
(dest/'十车道_第二阶段实验报告.html').write_text(html,encoding='utf8')
assert len(read('tables/unresolved.csv'))==1736 and len(read('tables/snapshots.csv'))==1800
assert len(read('tables/replay_comparison.csv'))==28 and len(read('tables/timeout_replay.csv'))==4
assert len(read('tables/results.csv'))==340 and len(read('tables/l3_transitions.csv'))==3000
assert len(read('tables/flagged.csv'))==65
shutil.copyfile('tables/results.csv',dest/'第二阶段_340次首跑结果.csv')
files=[f for f in Path('.').glob('*') if f.is_file() and f.suffix in ['.cs','.py','.part','.md','.log','.csv','.json']]
for k in ['plan76b','weights','requests','summary','tables']:
 files.extend(f for f in Path(k).rglob('*') if f.is_file() and not f.name.startswith('mid_'))
for k in ['raw','replay']:
 files.extend(f for f in Path(k).glob('*') if f.is_file())
files=sorted(set(files))
manifest=''.join(sha(f)+'  '+f.as_posix()+'\n' for f in files)
target=dest/'第二阶段_源码与证据链.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for f in files:z.write(f)
 z.writestr('SHA256SUMS.txt',manifest)
with zipfile.ZipFile(target) as z:
 assert not z.testzip()
 for f in files:assert hashlib.sha256(z.read(f.as_posix())).hexdigest()==sha(f)
print(len(files),len(html),target.stat().st_size)
print('binary',sum(int(x['bytes']) for f in Path('.').glob('manifest_*.csv') if '补充' not in f.name for x in read(f) if x['in_archive']=='0'))
