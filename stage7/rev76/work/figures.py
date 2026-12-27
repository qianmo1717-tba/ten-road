from pairs import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#cad4de','text.color':'#17314a','axes.labelcolor':'#17314a','xtick.color':'#36556d','ytick.color':'#36556d','font.size':10,'axes.titleweight':'bold','axes.titlecolor':'#17314a'})
C=['#1467A0','#087B71','#B64C22'];G='#e4edf1'
def title(fig,name,note):
 fig.text(.045,.95,name,size=18,weight='bold',va='top')
 fig.text(.045,.885,note,size=11,va='top',color='#44657b')
def savefig(f,name):
 f.savefig(out/(name+'.png'),dpi=170,facecolor='white');plt.close(f)
def org():
 data=[x for x in read(out/'means.csv') if x['batch']=='ORG']
 if len(data)!=24:return
 arms=[f'{i:03b}' for i in range(8)]
 qs=['3000','4000','5400'];xx=np.arange(8)
 fig,axes=plt.subplots(3,4,figsize=(15,8.5));fig.subplots_adjust(left=.095,right=.98,top=.79,bottom=.09,hspace=.45,wspace=.28)
 title(fig,'B01   |   八组策略在三档需求下的表现','每点为 10 个共同种子的等权均值。每幅图独立定标，纵向比较请读刻度。橙色为压力测试。')
 for i,q in enumerate(qs):
  rows=sorted([x for x in data if x['q_main']==q],key=lambda x:x['label']);assert len(rows)==8
  for j,(k,t) in enumerate(zip(['L','Q','W','E'],['入口 AP 汇入耗时 L（秒）','主线直行通过量 Q（辆/h）','主线预约延误 W（秒）','错过出口率 E（%）'])):
   ax=axes[i,j]
   a=np.array([float(x[k]) for x in rows]);b=a if k!='E' else np.array([float(x['E_hi']) for x in rows])
   if j==0:ax.set_ylabel(f'{int(q):,} 辆/h',labelpad=10,weight='bold',color=C[i])
   if not i:ax.set_title(t,pad=12,fontsize=12)
   ax.axhline(a[0],ls='--',lw=1,color='#8e9faa');ax.vlines(xx,a,b,color=C[i],lw=2)
   if any(b>a):ax.scatter(xx,b,s=32,color='white',edgecolor=C[i],zorder=3)
   ax.scatter(xx,a,s=32,color=C[i],zorder=3)
   ax.set_xticks(xx,arms,fontsize=9);ax.set_xlim(-.5,7.5)
   ax.grid(axis='y',color=G);ax.tick_params(length=0,pad=5);ax.ticklabel_format(style='plain',axis='y',useOffset=False)
   ax.yaxis.set_major_locator(MaxNLocator(4));ax.margins(y=.18)
 fig.text(.045,.022,'虚线为 000 组均值。E 的实心点只计确定错过，空心点把未决全部计作错过。组别依次表示出口分批、L3 准入、入口预留。',fontsize=10)
 savefig(fig,'B01_groups')
 rows=[x for x in read(out/'org_pairs.csv') if x['contrast']=='111-000']
 ci=[x for x in read(out/'contrasts.csv') if x['contrast']=='111-000']
 fig,axes=plt.subplots(2,2,figsize=(12,7));fig.subplots_adjust(left=.105,right=.97,top=.76,bottom=.12,hspace=.52,wspace=.28)
 title(fig,'B01   |   111 相对 000 的配对差','浅色点表示单个种子，实心菱形为均值，线段为共同种子配对重抽 20,000 次所得的 95% 区间。')
 for ax,k,t in zip(axes.ravel(),['L','Q','W','E'],['ΔL（秒）  负值节时','ΔQ（辆/h）  正值增加通过量','ΔW（秒）  负值减少延误','ΔE（百分点）  负值减少确定错过']):
  ax.set_title(t,loc='left',pad=8);ax.axvline(0,ls='--',lw=1,color='#8495A7')
  for i,q in enumerate(qs):
   z=[float(x[k]) for x in rows if x['q_main']==q];r=next(x for x in ci if x['q_main']==q)
   ax.scatter(z,i+np.linspace(-.17,.17,len(z)),s=18,color=C[i],alpha=.35)
   ax.plot([float(r[k+'_lower']),float(r[k+'_upper'])],[i,i],color=C[i],lw=3)
   ax.scatter(float(r[k]),i,marker='D',s=50,color=C[i],edgecolor='white',zorder=3)
  ax.set_yticks(range(3),['3,000','4,000','5,400']);ax.set_ylim(2.55,-.55);ax.grid(axis='x',color=G);ax.tick_params(length=0,pad=5)
 fig.text(.045,.03,'纵轴为主线需求（辆/h）。未决车辆按原记录保留，ΔE 仅展示两组确定错过率之差，最不利组合另见报告。',fontsize=10)
 savefig(fig,'B01_pairs')
def l3graph():
 tr=read(out/'l3_transitions.csv')
 fig,axes=plt.subplots(1,2,figsize=(12,6.5),gridspec_kw={'width_ratios':[1.2,1]});fig.subplots_adjust(left=.1,right=.97,top=.76,bottom=.16,wspace=.28)
 title(fig,'B02   |   L3 准入状态与期末积压','每种规则含 10 个种子。左图每一行对应一次运行，每格间隔 60 秒。右图按相同种子对比期末待入网车数。')
 labs=['MIX','PASS','SHARE','OPT','GAIN2','GAIN10'];m=[];a=axes[0]
 for k in labs:
  for seed in range(1762001,1762011):
   m.append([int(y['after']) for y in tr if y['scenario']==k and y['seed']==str(seed)])
 assert np.shape(m)==(60,50)
 a.imshow(m,cmap=matplotlib.colors.ListedColormap(['#a9d5d5','#BE582C','#ecc452']),vmin=0,vmax=2,aspect='auto',extent=(30,3030,60,0),interpolation='nearest')
 a.set_yticks(range(5,60,10),labs);a.set_xticks([60,600,1200,1800,2400,3000]);a.set_xlabel('评估时刻（秒）')
 for j in range(10,60,10):a.axhline(j,color='white',lw=2)
 a.set_title('每次评估后的车道状态',loc='left',pad=12)
 a=axes[1];xs=read(out/'l3_audit.csv')
 for i,k in enumerate(labs):
  vals=[int(float(y['pending'])) for y in xs if y['case']==k]
  a.scatter(vals,i+np.linspace(-.15,.15,10),color=C[2 if k=='PASS' else 1],alpha=.65,s=24)
 a.set_yticks(range(6),labs);a.invert_yaxis();a.grid(axis='x',color=G);a.set_xlabel('期末待入网（辆）');a.set_title('各规则下的积压',loc='left',pad=12)
 fig.text(.045,.035,'左图中浅青为混行，橙色为客专，黄色为清空中。固定客专从初始时刻生效，不计作动态切换。',fontsize=10)
 savefig(fig,'B02_L3')
if __name__=='__main__':org();l3graph()
