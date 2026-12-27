import subprocess,sys,hashlib
from road import *
base=Path(sys.argv[1])
git=['git','--git-dir='+str(base/'.git')]
ref=json.loads(Path('inventory.json').read_text())['base_head']
ls=subprocess.check_output(git+['ls-tree','-rz',ref]).split(b'\0')
idx={e.split(b'\t',1)[1].decode():e.split(b'\t',1)[0].split()[-1].decode() for e in ls if e}
report={}
for k,d in json.loads(Path('inventory.json').read_text())['base_files'].items():
 f=base/k
 assert sha(f)==d
 b=f.read_bytes()
 def oid(x):return hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
 report[k]='untracked' if k not in idx else 'equal' if oid(b)==idx[k] else 'EOL' if oid(b.replace(b'\r\n',b'\n'))==idx[k] else 'different'
from collections import Counter
print(Counter(report.values()))
Path('source_comparison.json').write_text(json.dumps(report,indent=2))
from csv import DictReader
req=read('private/requests/3000_760101_480.csv')
for variant in ['sl05','sl10','slzone05','slzone10','slcenter05','slcenter10']:
 folder=Path('private')/(variant+'_3000_760101_480_300')
 ids={t.get('id') for t in E.parse(folder/'trips.xml').findall('tripinfo')}
 print(variant,[(r['vehicle_id'],r['t_request'],r['type']) for r in req if float(r['t_request'])<300 and r['vehicle_id'] not in ids])
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':11})
a=[r for r in read('risk_windows.csv') if r['vehicle']=='R00023' and r['variant'].startswith('slcenter05')]
tt,x,y,v=np.array([[float(r[k]) for k in ['time','x','y','speed']] for r in a]).T
print(tt.min(),tt.max(),len(tt),x.min(),x.max())
fig,ax=plt.subplots(2,1,figsize=(10.6,5.9),sharex=True)
fig.subplots_adjust(left=.11,right=.965,top=.785,bottom=.15,hspace=.20)
fig.text(.07,.925,'入口末端停车时，车辆仍在横移',fontsize=19,color='#173957',weight='bold')
fig.text(.07,.86,'R00023    /    主线 3,000 辆/h    /    入口 480 辆/h    /    步长 0.05 s    /    种子 760101',color='#526a7c')
for j,(s,c,name) in enumerate([(v,'#196a8c','纵向速度（m/s）'),(y,'#00826c','横向位置（m）')]):
 u=ax[j];u.set_axisbelow(True);u.grid(axis='y',color='#dbe6ee');u.spines[['top','right','left']].set_visible(False)
 u.axvspan(267.85,270.30,color='#f4c785',alpha=.37);u.set_ylabel(name)
 u.plot(tt,s,color=c,lw=2.6);u.set_xlim(tt.min(),tt.max());u.tick_params(length=0,pad=7)
ax[0].set_ylim(-.04,max(.2,max(v)*1.25));ax[0].text(269.05,max(.13,max(v)*.7),'车头纵向位置保持在 229.990 m',ha='center',color='#804204')
ax[1].set_xlabel('仿真时间（s）');ax[1].text(267.98,max(y)-.45,'累计横移 2.902 m',color='#804204')
fig.text(.078,.025,'阴影标出连续停车横移的 49 个步间。数据来自车道居中方案的 300 s 联调，未计入 PILOT。',fontsize=10,color='#526a7c')
fig.savefig('R00023.png',dpi=155)
