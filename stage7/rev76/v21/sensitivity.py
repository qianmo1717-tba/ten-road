from pairs import *
data=load();replay=load('replay')
assert len(replay)==28
data.update(replay);calc(data,'sensitivity_')
for k in ['ORG','CTRL','L3']:
 for col in ['n_safety','n_timeouts','n_unresolved']:
  print(k,col,sum(int(v[col]) for v in replay.values() if v['batch']==k))
for row in read(out/'results.csv'):
 if int(row['n_timeouts']):
  r=replay[row['run_id']]
  print(row['run_id'],r['flag'],[(j,float(r[j])-float(row[j])) for j in cols[:5]])
from figures import *
fig,axes=plt.subplots(2,2,figsize=(12,7))
fig.subplots_adjust(left=.115,right=.96,top=.775,bottom=.125,hspace=.55,wspace=.32)
title(fig,'B03   |   四种汇入规划器的配对表现','4,000 辆/h，固定 111 与群体偏好 C2。浅色点为各个种子，深色菱形为十个种子的等权均值。')
for ax,k,t in zip(axes.ravel(),['L','Q','W','E'],['入口 AP 汇入耗时（秒）','主线直行通过量（辆/h）','主线全预约延误（秒）','确定错过出口率（%）']):
 ax.set_title(t,loc='left',pad=7)
 for i,method in enumerate(['TREE','FIRST','LARGEST','MPC']):
  z=[float(x[k]) for x in read(out/'ctrl_audit.csv') if x['planner']==method]
  assert len(z)==10
  c=C[1] if i==0 else C[0]
  ax.scatter(z,i+np.linspace(-.15,.15,10),s=23,color=c,alpha=.35)
  ax.scatter(mean(z),i,marker='D',s=62,color=c,edgecolor='white',zorder=3)
 ax.set_yticks(range(4),['TREE','FIRST','LARGEST','MPC']);ax.set_ylim(3.5,-.5);ax.grid(axis='x',color=G);ax.tick_params(length=0,pad=5)
fig.text(.045,.033,'使用全部 40 次首跑。MPC 的一次超时保留在内。横向位置为观测值，点的轻微纵向偏移仅用于区分种子。',fontsize=10)
savefig(fig,'B03_planners')
