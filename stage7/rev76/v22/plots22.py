from common import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
blue='#214867';orange='#bd4b2c';green='#007d73';grey='#92acb7';gold='#c18b23'
mpl.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'axes.spines.right':False,'axes.spines.top':False,'axes.spines.left':False,'axes.edgecolor':'#d0dce0','xtick.color':'#405766','ytick.color':'#405766','font.size':10,'axes.labelcolor':'#405766','axes.titlecolor':'#143449','text.color':'#143449','axes.titleweight':'bold','axes.titlepad':12})
qs=['4000','5400'];ws=['HOMO','UNIF','BIMODAL'];names=['同质','均匀','双峰'];wins=['far','near']
def get(k):return read(out/(k+'.csv'))
def fil(a,**kw):return [x for x in a if all(x[k]==v for k,v in kw.items())]
def one(a,**kw):
 b=fil(a,**kw);assert len(b)==1,kw;return b[0]
def mean(a,k):return st.mean(float(x[k]) for x in a)
def tot(a,k):return sum(float(x[k]) for x in a)
def count(a,k):return sum(abs(float(x[k]))>1e-7 for x in a)
def setax(ax,axis='x'):
 ax.set_axisbelow(True);ax.grid(axis=axis,color='#e2ebef',lw=.85);ax.tick_params(length=0,pad=7)
def savefig(n):
 plt.tight_layout(pad=1.2);plt.savefig(out/(n+'.png'),dpi=142,bbox_inches='tight');plt.close()
def charts():
 a=get('causal');r=get('baseline')
 fig,ax=plt.subplots(1,2,figsize=(10.6,3.6))
 for j,v in enumerate(['keep_use10','drop_use10']):
  vals=[100*mean(fil(a,q=q,window=k),v) for q in qs for k in wins]
  z=np.arange(4)+(j-.5)*.36
  ax[0].bar(z,vals,.34,color=[blue,green][j],label=['保持','撤去'][j]);ax[0].bar_label(ax[0].containers[-1],fmt='%.1f',padding=3,fontsize=9)
 ax[0].set_xticks(range(4),['4000 远','4000 近','5400 远','5400 近']);ax[0].set_ylim(0,134)
 ax[0].set_title('10 秒内使用原车对的比例（%）');ax[0].legend(ncol=2,loc='upper left',frameon=False);setax(ax[0],'y')
 z=['physical','formed10','use10','affected_R','affected_others']
 vals=[count(a,k) for k in z]
 ax[1].barh(range(5),vals,color=[green,grey,grey,blue,orange],height=.58);ax[1].bar_label(ax[1].containers[0],padding=4)
 ax[1].set_yticks(range(5),['后车速度','间隙形成','使用原车对','自身汇入耗时','其他 AP 耗时']);ax[1].invert_yaxis()
 ax[1].set_xlim(0,max(vals)*1.20+2);ax[1].set_title(f'{len(a)} 对中两分支结果不同的对数');setax(ax[1]);savefig('conversion')
 fig,axes=plt.subplots(1,2,figsize=(10.6,3.55))
 for ax,q in zip(axes,qs):
  setax(ax,'y');ax.axhline(0,color='#72828a',lw=.8)
  for j,w in enumerate(ws):
   for h,k in enumerate(wins):
    b=sorted(fil(a,q=q,window=k,world=w),key=lambda x:x['seed']);x=j*2+h
    u=[float(y['L']) for y in b]
    ax.scatter(np.linspace(x-.22,x+.22,len(u)),u,color=[blue,orange][h],s=26,alpha=.86)
    ax.plot([x-.24,x+.24],[st.mean(u)]*2,lw=2,color=green)
  ax.set_xticks(range(6),[t+'\n'+k for t in names for k in ['远','近']]);ax.set_title(q+' 辆/h'+(' · 常规' if q=='4000' else ' · 压力'))
 axes[0].set_ylabel('全体入口 AP 的 ΔL（秒）');savefig('spill')
 fig,axes=plt.subplots(1,2,figsize=(10.6,3.65))
 for ax,k,title in zip(axes,['unit_rate','L'],['人工后车采纳率（%）','全预约入口 AP 耗时 L（秒）']):
  setax(ax,'y')
  for j,w in enumerate(ws):
   for h,q in enumerate(qs):
    rows=fil(r,q=q,world=w);vs=[float(y[k]) for y in rows];x=j*2+h
    ax.scatter(np.linspace(x-.21,x+.21,len(vs)),vs,color=[blue,orange][h],s=22)
    ax.plot([x-.26,x+.26],[st.mean(vs)]*2,color=green,lw=2)
  ax.set_xticks(range(6),[t+'\n'+q for t in names for q in qs]);ax.set_title(title)
 savefig('world')
 fig,axes=plt.subplots(1,2,figsize=(10.6,3.9))
 d=get('distribution_ci')
 for ax,metric,title in zip(axes,['L','W'],['ΔL · 入口汇入耗时（秒）','ΔW · 主线延误（秒）']):
  setax(ax);ax.axvline(0,color='#526779',lw=1)
  labels=[]
  for j,(co,la) in enumerate([('UNIF-HOMO','均匀−同质'),('BIMODAL-HOMO','双峰−同质'),('BIMODAL-UNIF','双峰−均匀')]):
   for h,q in enumerate(qs):
    x=one(d,q=q,contrast=co,metric=metric);l,m,r=[float(x[k]) for k in ('lower','mean','upper')]
    ax.errorbar([m],[5-2*j-h],xerr=[[m-l],[r-m]],color=[blue,orange][h],capsize=3,marker='o',ms=5)
    labels.append(la+'  '+q)
  ax.set_yticks(range(5,-1,-1),labels);ax.set_ylim(-.5,5.5);ax.set_title(title)
 savefig('world_ci')
if __name__=='__main__':charts()

