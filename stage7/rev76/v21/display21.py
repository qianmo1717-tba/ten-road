from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import csv
mpl.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'axes.spines.right':False,'axes.spines.top':False,'axes.spines.left':False,'axes.edgecolor':'#d0dce0','xtick.color':'#405766','ytick.color':'#405766','font.size':10,'axes.labelcolor':'#405766','axes.titlecolor':'#143449','text.color':'#143449','axes.titleweight':'bold','axes.titlepad':12})
navy='#234966';rust='#bd5226';teal='#087e7e';gold='#c7942f'
out=Path('results')
def read(p):
 with Path(p).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def savefig(n):
 plt.tight_layout(pad=1.2);plt.savefig(out/(n+'.png'),dpi=155,bbox_inches='tight');plt.close()
def setax(ax,axis='x'):
 ax.set_axisbelow(True);ax.grid(axis=axis,color='#e6edf1',lw=.85);ax.tick_params(length=0,pad=7)
def forest():
 fig,axes=plt.subplots(1,3,figsize=(11,3.8))
 for k,(ax,q) in enumerate(zip(axes,['3000','4000','5400'])):
  setax(ax)
  ax.axvline(0,color='#547485',lw=1)
  for j,(name,colour) in enumerate([('../work/tables/contrasts.csv',navy),('results/v21_contrasts.csv',rust)]):
   rows={x['contrast']:x for x in read(name) if x['q_main']==q}
   for n,key in enumerate(['111-000','111-110','001-000','111-101']):
    x=rows[key];l,m,h=[float(x[c]) for c in ['L_lower','L','L_upper']];y=3-n+.11-.22*j
    ax.errorbar([m],[y],xerr=[[m-l],[h-m]],color=colour,capsize=3,marker='o' if not j else 'D',ms=5,lw=1.6,label=['Link1','Link2'][j] if n==0 else None)
  ax.set_yticks([3,2,1,0],['111−000','111−110','001−000','111−101'] if not k else ['']*4);ax.set_ylim(-.45,3.45)
  ax.set_title(q+' 辆/h'+(' · 压力' if k==2 else ' · 常规'));ax.set_xlabel('ΔL（秒）')
  if k==0:ax.legend(frameon=False,loc='lower right',fontsize=9)
 savefig('fig1')
def windows():
 fig,axes=plt.subplots(1,2,figsize=(10.6,3.8))
 for ax,tag in zip(axes,['old_','new_']):
  setax(ax,'y')
  for x in read(out/(tag+'windows.csv')):
   if x['q']!='5400':continue
   k=x['zone'];a=[int(x['use'+str(h)])/int(x['N'])*100 for h in [5,10,20,30,60,9999]]
   ax.plot(range(6),a,'o-',lw=2,ms=5,label={'all':'全部','near':'x ≥ −90 m','upstream':'x < −90 m'}[k],color={'all':navy,'near':teal,'upstream':rust}[k])
  ax.set_ylim(-3,105);ax.set_yticks([0,25,50,75,100]);ax.set_xticks(range(6),['5','10','20','30','60','至停表'])
  ax.set_xlabel('从发出调速到启动横移的允许时长（秒）');ax.set_title('Link1 · 5400' if tag=='old_' else 'Link2 · 5400')
  ax.legend(loc='lower right',fontsize=9,frameon=False)
 axes[0].set_ylabel('原车对使用率（%）');savefig('fig2')
def profile():
 a=[x for x in read(out/'zones_mean.csv') if x['q']=='5400' and x['pair']=='111-110']
 f,axes=plt.subplots(1,2,figsize=(10.6,3.65))
 for ax,k,label,col in zip(axes,['time_s','slow_s'],['区段行驶时间差（秒）','低于 5 m/s 的时间差（秒）'],[navy,teal]):
  setax(ax,'y');ax.axhline(0,color='#526779',lw=.8)
  for i,x in enumerate(a):
   l,m,h=[float(x[k+j]) for j in ['_lo','','_hi']]
   ax.bar(i,m,color=rust if i==1 else col,width=.56)
   ax.errorbar([i],[m],yerr=[[m-l],[h-m]],color='#294459',capsize=4,lw=1.2)
   ax.text(i,h+.068,f'{m:+.2f}',ha='center',fontsize=9)
  ax.set_ylim(-.35,2.9 if k=='time_s' else 3.9);ax.set_title(label)
  ax.set_xticks(range(5),['−400至\n−280','−280至\n−140','−140至\n−90','−90至\n0','0至\n汇入']);ax.set_xlabel('距入口鼻端位置（米）')
 savefig('fig3')
def ctrl():
 rows=[x for x in read(out/'early_ctrl_pairs.csv') if x['contrast'].startswith('TREE')]
 f,axes=plt.subplots(1,2,figsize=(10.6,3.45))
 for ax,k,title in zip(axes,['L','W'],['汇入耗时差 ΔL（秒）','主线延误差 ΔW（秒）']):
  setax(ax,'y');ax.axhline(0,color='#567',lw=1)
  for j,c in enumerate(['FIRST','LARGEST','MPC']):
   a=[float(x[k]) for x in rows if x['contrast']=='TREE-'+c];m=np.mean(a)
   ax.scatter(np.linspace(j-.18,j+.18,10),a,s=26,c=teal,alpha=.8)
   ax.plot([j-.25,j+.25],[m,m],color=rust,lw=2.4)
  ax.set_xticks(range(3),['TREE−FIRST','TREE−LARGEST','TREE−MPC']);ax.set_title(title)
 savefig('fig4')
if __name__=='__main__':
 profile();ctrl()
 if (out/'new_windows.csv').exists():forest();windows()

