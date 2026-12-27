from display21 import *
import base64,markdown,statistics as st
from collections import Counter
from bs4 import BeautifulSoup
dest=Path('../outputs')
def res(name):return read(out/(name+'.csv'))
def old(name):return read(Path('../work/tables')/(name+'.csv'))
def num(r,k):return float(r[k])
def total(a,k):return sum(int(x[k]) for x in a)
def avg(a,k):return st.mean(num(x,k) for x in a)
def pct(x,n):return f'{100*x/n:.1f}%'
def tbl(h,rows):
 return '\n| '+' | '.join(h.split())+' |\n|'+'---|'*len(h.split())+'\n'+''.join('| '+' | '.join(map(str,r))+' |\n' for r in rows)
def fig(n):
 return '<img alt="对照图 '+str(n)+'" src="data:image/png;base64,'+base64.b64encode((out/('fig'+str(n)+'.png')).read_bytes()).decode()+'">'
def filt(a,**kw):return [x for x in a if all(x[k]==v for k,v in kw.items())]
def one(a,**kw):
 b=filt(a,**kw);assert len(b)==1,(len(b),kw);return b[0]
def ci(x,k,n=3):return f"{num(x,k):+.{n}f} [{num(x,k+'_lower'):.{n}f}, {num(x,k+'_upper'):.{n}f}]"
def tabcmp(c,keys):
 rows=[]
 for q,k in keys:
  x=one(c,q_main=q,contrast=k)
  rows.append([q,k,ci(x,'L'),ci(x,'Q',1),ci(x,'W'),f"{float(x['E_min']):+.2f} 至 {float(x['E_max']):+.2f}"])
 return tbl('需求 对照 ΔL（秒） ΔQ（辆/h） ΔW（秒） ΔE识别范围（百分点）',rows)
def block(a):
 rows=[]
 for x in a:
  rows.append([x['q_main'],x['label'],f"{float(x['L']):.3f}",f"{float(x['Q']):.1f}",f"{float(x['W']):.2f}",f"{float(x['W_car']):.2f}",f"{float(x['W_truck']):.2f}",f"{float(x['E']):.2f}–{float(x['E_hi']):.2f}",x['n_unresolved'],x['flags']])
 return tbl('需求 策略 L Q W 客车W 货车W E下上界% 未决 标记',rows)
qs=['3000','4000','5400']
def main():
 data=res('v21_results');a=old('results');means=res('v21_means');c=res('v21_contrasts');org=filt(data,batch='ORG')
 assert len(data)==280 and len(a)==340 and len(org)==240
 oldc=old('contrasts')
 flags=sum(x['flag']!='clear' for x in data);n=total(data,'n_unresolved')
 tp=[];chan=[];sens=[];miss=[];queue=[];timepoints={}
 for tag,name in [('old_','Link1'),('new_','Link2')]:
  for p in ['111-110','001-000','111-000']:
   z=filt(res(tag+'time_parts'),pair=p,q='5400')
   w,b,f,l=[avg(z,k) for k in ['wait','to_first','post_first','L']]
   timepoints[name,p]=(b,l)
   tp.append([name,p,total(z,'n'),*(f'{v:+.3f}' for v in (w,b,f,l)),pct(b,l),sum(float(x['L'])>0 for x in z)])
  for q in qs:
   x=one(res(tag+'pooled'),q=q);y=one(res(tag+'windows'),q=q,zone='all')
   z=[r for r in res(tag+'conversion') if r['run_id'].split('-')[1]==q]
   chan.append([name,q,total(z,'requests'),total(z,'delivered'),total(z,'accepted'),total(z,'speed'),x['N'],x['avail'],x['held1'],x['hit'],pct(int(x['hit']),int(x['N'])),total(z,'lateral')])
  for s,label in [('all','全部'),('upstream','−90 m 上游'),('near','−90 m 起')]:
   x=one(res(tag+'windows'),q='5400',zone=s)
   sens.append([name,label,x['N']]+[pct(int(x['use'+k]),int(x['N'])) for k in ('5','10','20','30','60','9999')])
  rt=res('extended_rates' if name=='Link1' else 'link2_rates')
  for arm in (['000','110','111','PASS','MIX'] if name=='Link1' else ['000','110','111']):
   b='L3' if arm in ['PASS','MIX'] else 'ORG';q='4000' if b=='L3' else '5400'
   g=filt(a if name=='Link1' else data,batch=b,q_main=q,label=arm)
   r=[x for x in rt if x['run_id'] in {y['run_id'] for y in g}]
   miss.append([name,q,arm,total(g,'n_unresolved'),total(r,'late_exit' if name=='Link1' else 'success'),total(r,'late_miss' if name=='Link1' else 'miss'),total(r,'remaining'),f"{avg(g,'E'):.2f}–{avg(g,'E_hi'):.2f}",f"{avg(r,'E_final'):.2f}"])
  for x in res(tag+'queue_groups'):
   queue.append([name,x['batch'],dict(joint='两段相加超时',queue_over='入网等待超时',road_over='在途超时',unknown='未定')[x['part']],x['n'],x['miss'],round(float(x['wait50']),1),round(float(x['travel50']),1)])
 b,l=timepoints['Link2','111-110'];p=one(c,contrast='111-110',q_main='5400');u=one(c,contrast='111-000',q_main='4000')
 s=one(res('new_windows'),q='5400',zone='all')
 oldr=one(res('old_extended_pairs'),pair='111-000');newr=one(res('new_extended_pairs'),pair='111-000')
 m=res('matched_versions');same=filt(res('same_target'),identical='1')
 ranks=[x for x in res('rank_audit') if x['run_id'].startswith('ORG')];loss=res('loser_summary')
 ctrl=[];d=res('choice_audit')
 for method in ['FIRST','LARGEST','MPC','TREE']:
  g=filt(d,planner=method);r=one(means,batch='CTRL',label=method)
  ctrl.append([method,total(g,'calls'),total(g,'candidates'),total(g,'empty'),pct(total(g,'selected'),total(g,'calls')),pct(total(g,'veto'),total(g,'attempts')),str(total(g,'matched'))+'/'+str(total(g,'cohort')),f"{float(r['ms95']):.2f}",f"{float(r['L']):.3f}"])
 z=filt(d,planner='TREE')
 faults=res('fault21');safety=res('checked');ext=res('link2_rates')
 risk=sum(float(x['fail'])>0 for x in safety);rr=Counter(x['reason'] for x in res('empty_reasons'))
 maincheck=filt(safety,folder='main');assert len(maincheck)==280
 q1=one(res('new_pooled'),q='5400')
 ffiles=res('files');limits=total(data,'n_timeouts')
 md=f"""# 十车道 · 第二阶段实验复核与整组复跑

**2026 年 12 月 27 日　｜　7.6-P3.Link1 → P3.Link2　｜　开发实验，暂缓第三阶段**

> 5400 辆/h 下，在已有出口与 L3 策略时加入 S3，新版入口自动客车平均汇入时间变化为 **{ci(p,'L')} 秒**。其中 {b:+.3f} 秒发生在入网后至首次调用规划器之间。新版压力档在 −90 m 上游发出的有效调速中，10 秒内由入口车使用原车对的比例仅为 3.7%，到达 −90 m 后为 98.8%。统一选隙候选后，TREE 和确定性 MPC 的汇入耗时在 10 对种子上均相同。当前数据不支持将联合策略或交互预测表述为稳定节时方案。

## 01　样本、版本与验收状态

| 版本及批次 | 主运行 | 需复核 | 说明 |
|---|---:|---:|---|
| Link1 全部 | 340 | 65 | B01 240、B02 60、B03 40 均原样保留 |
| Link2 B01 | 240 | {sum(x['flag']!='clear' for x in org)} | 30 个八组块，三档均完整 |
| Link2 B03 | 40 | {flags-sum(x['flag']!='clear' for x in org)} | 4000 辆/h，每个种子四法齐备 |
| B02 追查 | 原 60 | 10 | 规则与程序未改，只复核原日志并追踪未决车辆 |

两版共 620 条不同版本的主运行记录，复用了同一批开发种子，不能当作 620 个独立样本。补充回放、故障注入及回归另计。两份运行清单逐项校对，B01、B02、B03 依次为 1761001–1761010、1762001–1762010、1763001–1763010。先完成 18 次 PILOT，000 基线 144 项比对和 3 次复跑 39 项比对全部一致。其后先核对 3000 辆/h、1761001 的完整八组，再开始余下运行。计时字段不作可重复性哈希。

研究对象为京哈高速双向十车道先入后出原型，模拟研究方向五条主线车道。入口流量 480 辆/h，主线及入口货车占比 50% 和 15%，自动驾驶渗透率 20%，覆盖率与接受率均为 50%。入口与出口鼻端相隔 4200 m，加速段 230 m。使用独立 IDM、受约束 MOBIL、五次横移，固定 C2 群体信息。保留 SUMO 历史对照。合成交通和开发模型仅供机制检验，不代表现场标定。

**判据保持不变。** 统计窗 [600,2400) 秒，仿真到 3000 秒，逐车随访 600 秒。L 为入口自动客车从预约到完全汇入的截尾均值，Q 为统计窗内主线直行车首次过 D＋500 m 断面的折算流量，W 为全预约主线相对固定自由流时间的非负延误，E 分母为两来源全部计划驶出车。对照均为前者减后者。10 个种子等权，四指标同组配对重抽 20000 次，随机数 7612026，方括号为双侧 95% 百分位区间。E 的未决识别范围用两组上下界交叉相减，与抽样区间分开。

## 02　三项策略对照

三位数字依次表示 S1 出口分批换道、S2 第三车道准入、S3 入口间隙预留。111 保留为后续基线，000 为全关对照。4000 辆/h 下新版 111−000 的 ΔL 为 **{ci(u,'L')} 秒**。111−101 检查 S2 的条件贡献，111−110 和 001−000 检查不同背景下的 S3。负的 ΔL 才表示节时。

{fig(1)}

*图 1　两版 ΔL 和配对区间。各面板横轴不同，5400 单列为压力测试。*

{tabcmp(c,[(q,k) for q in qs for k in ('111-000','111-101','111-110','001-000')])}

原版 111−000 的 ΔL 为 +0.036、+0.068、+2.575 秒。跨版本比较只检验结果稳定性。B01 同时改变了争用裁决和记录流程，B03 还统一了候选构造，不能把版本差直接解释为某一个参数的因果作用。所有主效应、条件效应及交互项保留在配对表。

## 03　调速后，入口车何时用上目标间隙

每条 S3 请求记录入口车 R、主线后车 F 和前车 P。按 0.2 秒追踪同一车对，动态余量同时非负记为间隙形成，连续至少 1 秒记为保持。调速指令令纵向加速度相对原计算值降低才记为有效。使用指 R 在给定窗口内对原 F、P 启动实际横移。保持与使用是并列观察，可在保持满一秒之前启动。统计包含整场所有入口车型，单车可多次请求。最右的内移指接受请求的主线车横移。

{tbl('版本 需求 请求 送达 接受 调速 有效 形成 保持1秒 10秒使用 使用率 内移',chan)}

原版 5400 档共 68747 次有效调速，51433 次发生在 −90 m 上游。上游 1929 次在 10 秒内进入原车对，靠近鼻端的 17314 次中有 17128 次在 10 秒内进入。两类观察起点的可用行驶时间不同，无法由使用率推出调速的净收益。原版另有 39333 次在 10 秒后对应原车对，未必全程保持。10 秒内有 40 次记录到其他车先使用，单纯归因于间隙被抢占缺乏支持。

{fig(2)}

*图 2　压力档的窗口敏感性。末点用 3000 秒停表前可见记录，横轴为离散观察窗口。*

{tbl('版本 请求位置 有效 5秒 10秒 20秒 30秒 60秒 至停表',sens)}

**调速增加，短时使用率没有提高。** 压力档有效调速由 68747 次增至 68958 次，10 秒内使用次数只由 19057 增至 19060。观察至停表的匹配率从 84.9% 降至 71.6%。请求归属也随裁决规则改变，因此不能把这 13.3 个百分点直接解释为道路容量损失。两版压力档主线应请求内移均为零。按运行号和 R 去重，原版压力档 6994 个有有效调速的车次中，3994 个至少一次在 10 秒内用上目标间隙。新版为 {s['within10']}/{s['cases']}。新版有 {s['end']} 条有效记录距停表不足 10 秒。车对后续重合不能证明这个间隙由该次调速创造，空侧也按原空标识匹配。

S3 未输出完整的事前间隙概率。诊断按当前车速外推至 x＝65 m，最长 10 秒，用当下动态余量加相对位移构造代理。旧版压力档代理判开放 32018 次，30862 次实际出现非负余量，18985 次在 10 秒内进入。新版依次为 {q1['pred']}、{q1['pred_to_gap']}、{q1['pred_to_use']}。代理仅用于解释，不能充当预测精度或真实安全许可。安全判定仍由原执行层完成。

## 04　延误从哪里累积

同种子按预约车号逐一配对，三段分别从预约到入网、从入网到首次 M5 调用、从首次调用到完全汇入。三段之和逐种子核回主指标。下表仅列压力档，末列为 10 对中耗时增加的种子数。

{tbl('版本 对照 AP车次 等待秒 首次规划前秒 规划后秒 总差秒 规划前占比 增时种子',tp)}

{fig(3)}

*图 3　Link1 压力档 111−110，按原始 0.1 秒轨迹分段，误差线为种子配对区间。*

增加最多的是鼻端上游 280 至 140 m。该段平均时间增加 1.677 秒 [0.992, 2.401]，低于 5 m/s 的时间增加 2.627 秒，平均速度下降约 0.53 m/s。低速时间可以替代原先较快的行驶时间，故增量可以超过总耗时差。入网至 −280 m 也增加 0.705 秒。空间分段按首次过线计，规划时点按决策日志计，二者有采样误差。

原版 111−110 的 412 个配对车次中，211 个在 111 下没有以自己为请求者的有效调速，其平均耗时仍增加 2.83 秒。观察与排队向上游传播的解释一致。按使用结果分组是事后分层，无法独立证明传播方向和因果机制。
"""

 md+=f"""
## 05　出口未决与第三车道准入

原 65 个标记由 61 次仅出口未决、3 次仅超时和 1 次两者重叠构成。1736 辆中 1415 辆在各自截止后、3000 秒前过鼻端，315 辆到停表仍在网，6 辆未入网。对后两类涉及的 50 次运行保持背景到达至 4500 秒，原预约前缀和前 3000 秒逐帧状态一致。1690 辆成功驶出，46 辆错过，未定为零。新版按相同规则单独追查，未决 {n}，后续成功 {total(ext,'success')}，错过 {total(ext,'miss')}，仍未决 {total(ext,'remaining')}。

{tbl('版本 需求 组别 未决 后续成功 最终错过 仍未定 原E界限% 追访E%',miss)}

*E 均为各运行率的种子等权均值。后续成功和最终错过仅列首窗未决子集。*

原版压力档 111−000 的 E 识别范围为 −3.53 至 +5.74 个百分点。追访差值为 {float(oldr['diff']):+.3f} [{float(oldr['lower']):.3f}, {float(oldr['upper']):.3f}] 个百分点。新版追访差值为 {float(newr['diff']):+.3f} [{float(newr['lower']):.3f}, {float(newr['upper']):.3f}] 个百分点。追访保留原预约分母，仅为窗口敏感性分析，不覆盖原判定。

{tbl('版本 批次 超时构成 辆数 最终错过 入网等待中位秒 入网到鼻端中位秒',queue)}

先判等待是否单独超过 600 秒，再判在途是否单独超过 600 秒，余下为相加超时。原版全部 46 个最终错过都在两段相加超时组。分解可定位统计截断的来源，不能据此将排队归为唯一成因。

### B02　固定客专的代价与动态规则的触发条件

{block(filt(old('means'),batch='L3'))}

60 次共 3000 条评估记录。OPT、GAIN2、GAIN10 和 SHARE 四个动态组各有 480/500 次被保护条件挡下。OPT 余下 20 次的相对收益在 −34.53% 至 −20.19%，低于 5% 门槛。SHARE 的 20 次保持原状。四组实际切换均为零。程序按低速车数、货车负荷和可见出口需求联合保护，没有逐项原因日志，不能进一步断言由哪一项主导。固定 PASS 相比 MIX，货车延误从 31.12 秒增到 314.55 秒。固定客专在这个需求组合下代价明显。动态准入的收益尚无可辨识证据。

## 06　同一候选集下的规划器对照

原版 FIRST、LARGEST、MPC 分别有 435、753、435 次无候选。对这 30 个原运行另做带筛选计数的回放，状态哈希全部一致。{rr['geometry_speed']} 次没有满足横移位置、剩余长度和速度的组合，{rr['disjoint']} 次前后分别有可行解但无共同解，{rr['front']} 次前侧无解，{rr['rear']} 次后侧无解。原 TREE 对两种响应分别求低代价，用软风险项处理间距，未用相同的硬几何与双侧净距过滤。其零次空集不能直接解释为预测优越。

Link2 在每个实际状态下只生成一次候选集，按车对、首步动作和次步动作枚举。用 2 秒接近和最长 8 秒外推，同时核查两种后车响应，空侧统一取 150 m 代理。四法共用约束、限幅和实时横移复核。FIRST 先比到达时刻，LARGEST 先比净距。MPC 采用确定性代价 C₀，TREE 用 C₀＋p(C让−C₀)。只有后两者用于分离响应加权的增量。此处 TREE 采用共同动作的期望代价，未保留旧版可随响应分别优化次步动作的完整分支能力。闭环轨迹会分化，不要求不同运行的候选数完全相同。

{tbl('方法 调用 候选 空集 选中率 横移否决率 原车对吻合 P95毫秒 L秒',ctrl)}

选中率分母为全程规划调用，否决率分母为入口 AP 实际发起的横移尝试。P95 为运行内百分位再按种子平均，含同状态的影子计算，不能作为单一算法生产耗时。吻合率用统计窗 AP 最后一次非空预测与实际发起横移车对比对，不等于预测强制锁定间隙。全部 {total(d,'calls')} 次调用均检查四法选择是否符合各自目标。

{tabcmp(c,[('4000','TREE-'+j) for j in ['MPC','FIRST','LARGEST']])}

{fig(4)}

*图 4　各方法的 10 对种子差，蓝绿点为单对结果，橙线为均值。*

在 TREE 的 {total(z,'selected')} 个非空决策中，同状态下与 MPC 的最优候选不同 {total(z,'different')} 次，首步不同 {total(z,'diff_j')} 次，限幅并计入执行层偏置后仍不同 {total(z,'diff_cap')} 次。另按种子、车辆和时刻配对两条实际轨迹，有 {len(res('control_difference'))} 个相交记录的实发加速度差超过 0.00001 m/s²，包含后续传播。TREE 与 MPC 的 L、Q、E 均为十对零差，W 平均差仅 −0.0002 秒。**没有证据支持响应概率产生独立节时收益。** 相对最大净距法的 0.893 秒节时反映选隙规则整体差别，不能单独归功于交互预测。

## 07　争用裁决、安全与运行质量

原版按运行、时刻、目标后车和前车去重，确认 38555 个同车对争用事件，82450 条已接受请求，涉及 4806 个目标车次和 10436 个请求车次。这里统计请求冲突，不能等同于重复执行。

Link2 对同刻 S1 和 S3 已接受提案先检查可行性，再按净收益降序、剩余合法时间升序和请求车号升序裁决。执行时再次检查横移。代价权重按原方案为 0.30、0.25、0.25、0.10、0.10，前三项按试跑尺度归一。局部收益用相对运动、预计延误与出口紧迫程度近似，舒适和干预项为启发式代价。只在同一决策时刻排他，调速以目标车为资源，横移以车道和相邻车对为资源。未实现跨周期独占，也没有估计每个候选的整网反事实收益。

新版 B01 按同一车对定义识别出 38506 组争用。新版 B01 共 {total(ranks,'proposals')} 条提案，预筛排除 {total(ranks,'pre_reject')} 条，目标忙 {total(ranks,'busy')} 条，空间占用 {total(ranks,'space')} 条，二次复核未通过 {total(ranks,'recheck')} 条。重读排序日志，核验同刻无重复获选车辆或资源。新旧轨迹哈希相同的 {len(same)} 个开 S3 运行中，{total(same,'common_target')} 次同一时刻对同一目标车的调速有 {total(same,'changed_owner')} 次请求归属发生改变。这说明归属变化可以与物理轨迹不变同时出现。

{tbl('批次 被占请求 车次 单车最多被占 后来获指令 等待中位秒 P95秒 最长秒',[[x['group'],x['n'],x['owners'],x['rejections_max'],x['observed'],*[round(float(x[k]),2) for k in ('p50','p95','max_s')]] for x in loss])}

等待时间按同一请求者下次成功获指令计算，只统计可观察记录。未再获指令可能因已汇入、离开适用区或停表，不能从条件分位数推断无长期挤占。

### 200 毫秒边界与故障注入

原 4 次超时均按原车号、时点和记录延迟注入，均复现原状态。单元测试覆盖 200 ms 边界及超时撤销。新版另在同车最近规划周期注入，时间以表中实测为准。过期结果丢弃，退路指令取纵向上界与 −1 的较小值，再经执行层偏置、限幅和加加速度限制。逐帧独立核查车体重叠方向相邻车的动态净距、制动余量及实发加速度，直至汇入。

{tbl('版本 种子 车辆 时点秒 注入毫秒 退路指令 首帧加速度 最小动态余量m 最小制动余量m 核验',[[name,x['run_id'].split('-')[2],x['R'],x['t'],round(float(x['injected_ms']),2),float(x['command']),*[round(float(x[k]),3) for k in ('a1','min_dynamic','min_brake')],x['verified']] for name,ls in [('Link1',res('faults')),('Link2',faults)] for x in ls])}

核验值 1 表示个案通过。逐帧速度为单精度，反算加加速度使用 0.001 的数值误差检查，仿真器仍按原 4 m/s³ 约束。原版 151 条诊断复现的前 3000 秒均匹配，其中一次初次尝试在 1054.2 秒发生额外超时（R00119，225.2019 ms），失败目录保留。故障注入为可控延迟，不能替代随机故障覆盖或实车安全验证。

新版 280 次主运行的输入哈希、分母及车辆守恒已复核。{total(data,'n_ap')} 个统计窗内的入口 AP 车次中 {total(data,'n_merge')} 个完成汇入。n_safety 合计 {total(data,'n_safety')}，未验证项 {total(data,'n_unverified')}，自然超时 {limits}，控制器计时峰值 {max(num(x,'msmax') for x in data):.2f} ms。全程独立扫描 {total(maincheck,'scan_checks'):,} 次相邻关系，最小动态余量 {min(num(x,'scan_min_margin') for x in maincheck):.3f} m。汇总表 checked.csv 的 {len(safety)} 份扫描中，{risk} 份有非计时风险项。{len(res('link2_prefix'))} 次新版补充回放的原窗口状态哈希一致。未决和超时各自保留，检查器仍标记 {flags} 次新版主运行。

## 08　第三阶段决定与证据边界

**暂缓 INFO / LAYER 正式放行。冻结 Link1、Link2 和 111 基线，停止本轮调参。** 约定的正式判据要求 L 区间上界小于零，Q 下界不低于零，W、E 上界不高于零。退化零差不能判通过。当前仅为开发样本，存在首窗标记，未满足联合判据。未启用全新正式种子，未执行正式多重检验。本轮没有变更阈值，没有续调 P4A/P4B，没有将延长追访结果回填，也没有删除压力档或失败尝试。

建议论文研究入口车仍在排队时，提前向主线后车调速能否形成及时可用的间隙。目前证据将问题定位到时机、排队和执行转化，尚不能把全部延误归给单次请求。若继续，先在独立协议下比较同一交通快照中启用与撤去单条请求的差异，观察上游队列和原车对使用情况，预登记观察窗口、退出条件与全预约保护指标。原方案的增益证据与可复现性检查必须分别评价。进入 C3 前还需证明同车更新能在统一候选和相同状态下持续改变实发动作。此建议未计入本轮实验。

## 附表　Link2 全部 B01 组均值

{block(filt(means,batch='ORG'))}

### 复核索引

原始运行按版本和运行号分目录保存。源码包包括原版主表及异常索引、新版主表、配对表、逐车随访、空候选原因、争用排序复核、时间分解、故障回放、程序和输入配置。files.csv 收录 {len(ffiles):,} 个文件的相对路径、字节数与 SHA-256，约 {total(ffiles,'bytes')/1e9:.1f} GB。逐帧 states.bin 与逐请求 old_S3.csv.gz、new_S3.csv.gz 置于本地工作区。任何跨版联结均须同时使用版本及运行号。原始数据和报告均为研究开发证据，不提供现场运行安全保证。
"""
 css="""body{font-family:'Microsoft YaHei','Noto Sans SC',sans-serif;margin:0;color:#19374a;background:#eef3f5;line-height:1.8}main{max-width:1120px;margin:24px auto;background:white;padding:4.5%;border-top:7px solid #097e7b}h1{letter-spacing:.015em;font-size:2em;line-height:1.4}h2{margin-top:2.6em;border-top:2px solid #d2e6e6;padding-top:.7em;color:#076561;font-size:1.42em}h3{margin-top:1.8em}p{margin:.9em 0}blockquote{background:#eaf6f3;border-left:4px solid #088783;margin:1.6em 0;padding:.5em 1.4em}table{border-collapse:collapse;width:100%;font-size:13px;text-align:right;font-variant-numeric:tabular-nums}th{color:white;background:#234966}th,td{padding:7px 8px;white-space:nowrap;border-bottom:1px solid #dce7ea}tr:nth-child(even){background:#f3f7fa}td:first-child,th:first-child{text-align:left}section{overflow-x:auto;margin:18px 0}img{width:100%;display:block}em{color:#456276;font-size:14px;font-style:normal}@media print{main{margin:0;padding:0}body{font-size:10pt;background:white}table{font-size:7pt}th,td{padding:3pt}th{color:black;background:white}tr,img{break-inside:avoid}h2,h3{break-after:avoid}section{overflow:visible}}"""
 body=markdown.markdown(md,extensions=['tables']).replace('<table>','<section><table>').replace('</table>','</table></section>')
 html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>十车道 · 第二阶段 2.1 复核与整组实验</title><style>'+css+'</style><main>'+body+'</main></html>'
 soup=BeautifulSoup(html,'html.parser');print(len(soup.find_all('table')),len(soup.find_all('img')))
 assert len(soup.find_all('img'))==4 and len(soup.find_all('table'))>=12
 assert all(len(row.find_all(['td','th']))==len(table.find_all('th')) for table in soup.find_all('table') for row in table.find_all('tr'))
 (dest/'十车道_第二阶段2.1实验报告.html').write_text(html,encoding='utf8')
 (out/'report.md').write_text(md,encoding='utf8')
if __name__=='__main__':main()



