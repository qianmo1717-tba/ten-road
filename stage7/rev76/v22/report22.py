from plots22 import *
from bs4 import BeautifulSoup
import markdown,base64
o=Path('../outputs')
def table(fields,rows):
 keys=fields.split()
 return '\n| '+' | '.join(keys)+' |\n|'+'---|'*len(keys)+'\n'+''.join('| '+' | '.join(map(str,x))+' |\n' for x in rows)
def pct(x,n):return f'{100*x/n:.1f}%'
def img(name,alt):
 return '<img alt="'+alt+'" src="data:image/png;base64,'+base64.b64encode((out/(name+'.png')).read_bytes()).decode()+'">'
def ci(z,n=3):return f"{float(z['mean']):+.{n}f} [{float(z['lower']):.{n}f}, {float(z['upper']):.{n}f}]"
def make():
 a=get('causal');base=get('baseline');e=get('exit_rates');runs=get('runs');aux=get('extended');b=get('bounds')
 n=len(a);f=tot(a,'physical');hits=count(a,'use10');rt=count(a,'target_L');other=tot(a,'affected_others')
 pairs=get('paired_ci');dc=get('distribution_ci');cc=get('clustered_ci')
 xx=get('same_event');safety=get('safety')
 breakdown=[]
 flow=[];effects=[];world=[];summary=[];outcomes=[];mix=[];loss=[];app=[]
 fmt={'far':'远端','near':'近端'}
 for q in qs:
  for w,label in zip(ws,names):
   z=fil(base,q=q,world=w)
   world.append([q,label,round(mean(z,'mean'),3),round(mean(z,'sd'),2),int(tot(z,'units')),pct(tot(z,'unit_yes'),tot(z,'units')),int(tot(z,'effective')),f"{mean(z,'L'):.3f}",f"{mean(z,'Q'):.1f}",f"{mean(z,'W'):.2f}",f"{mean(z,'E'):.2f}–{mean(z,'E_hi'):.2f}"])
   for k in wins:
    y=fil(a,q=q,window=k,world=w)
    if not y:continue
    p=lambda v:one(pairs,q=q,window=k,world=w,metric=v)
    effects.append([q,label,fmt[k],len(y),int(tot(y,'physical')),count(y,'use10'),ci(p('target_L')),ci(p('L')),int(tot(y,'affected_others'))])
  for k in wins:
   z=fil(a,q=q,window=k)
   b0=fil(z,takeover='1');b1=fil(z,takeover='0',physical='0');b2=fil(z,takeover='0',physical='1')
   assert len(b0)+len(b1)+len(b2)==len(z)
   breakdown.append([q,fmt[k],len(b0),len(b1),len(b2),count(z,'affected_others'),sum(float(x['L'])< -1e-8 for x in z),sum(float(x['L'])>1e-8 for x in z)])
   flow.append([q,fmt[k],len(z)]+[int(tot(z,j)) for j in ['effective','takeover','physical','identical','keep_use10','drop_use10','keep_use30','drop_use30']])
   p=lambda v:one(cc,q=q,window=k,metric=v)
   summary.append([q,fmt[k],*[ci(p(j),2 if j!='vF2' else 3) for j in ['vF2','slow30','L','Q','W']],f"{mean(z,'E_low'):+.2f} 至 {mean(z,'E_high'):+.2f}",ci(p('E_final'),2)])
   app.append([q,fmt[k],*[count(z,j) for j in ['formed10','hold10','use10','use30','same_ever','target_L','slow30','other_AP_changed','L','Q','W','E']]])
  for lab0,lab1 in [(1,0),(2,0),(2,1)]:
   contrast=ws[lab0]+'-'+ws[lab1];p=lambda v:one(dc,q=q,contrast=contrast,metric=v)
   mix.append([q,names[lab0]+'−'+names[lab1],ci(p('unit_rate'),2),ci(p('L')),ci(p('Q'),1),ci(p('W')),ci(p('E_final'),2)])
  for kind in ('keep','far','near'):
   z=fil(runs,q_main=q,arm22=kind);ids={r['study_id'] for r in z};ee=[x for x in e if x['study_id'] in ids]
   outcomes.append([q,{'keep':'保持','far':'撤远端','near':'撤近端'}[kind],len(z),sum(x['flag']!='clear' for x in z),*[int(tot(ee,k)) for k in ['n','success','miss','unresolved']],int(tot(z,'n_timeouts')),int(tot(z,'n_safety'))])
 for band,name in [('low','低于 15°'),('mid','15° 至不足 30°'),('high','30° 及以上')]:
  z=fil(get('response_bands'),world='UNIF',band=band)
  loss.append([name,int(tot(z,'units')),pct(tot(z,'prob'),tot(z,'units')),pct(tot(z,'unit_yes'),tot(z,'units')),int(tot(z,'speed')),int(tot(z,'effective'))])
 t=one(a,group='5400_1761003_UNIF',window='near')
 bounds=[int(tot(b,j)) for j in ('nonempty','maybe_choice','maybe_first','maybe_advice')]
 gate=tot(runs,'n_timeouts')+tot(runs,'n_safety')+tot(runs,'n_unverified')+tot(aux,'fail')
 ng=sum(r['flag']!='clear' for r in runs)
 md=f"""# 考虑异质性社会价值取向的高速合流区自动驾驶车辆汇入控制模型

**第二阶段收尾报告　｜　2.2 单请求反事实实验与第三阶段衔接　｜　2026 年 12 月 27 日**

> 保持一条获选调速请求，与在同一时刻撤去它相比，{n} 对中有 {int(f)} 对改变了目标后车的速度，{hits} 对改变了入口车 10 秒内对原车对的使用，{rt} 对改变了请求车自身汇入耗时，{int(other)} 对影响至少一辆其他入口自动客车。单车动作与全网结果必须分开评价。

**决定**　第二阶段开发实验收尾。保留 P3.Link1、P3.Link2、111 及本次独立副本。第三阶段可准备同车信息更新的离线验证，当前不放行 INFO / LAYER 全量运行或正式验证。

## 1　原有证据及本次补充

| 版本 | 主运行 | 主要结果及局限 |
|---|---:|---|
| Link1 | 340 | B01 240、B02 60、B03 40。65 次复核标记，4 个超时已注入复现。1736 个出口未决中 46 个最终错过 |
| Link2 | 280 | 重跑 B01 和 B03。52 次首窗未决，1014 个车次中 36 个最终错过。B02 保持原版 |
| 2.2 | {len(runs)} | 60 次三种驾驶人背景运行和 {n} 次单请求撤去。另有 {len(aux)} 次延长回放，仅追查结局 |

Link2 中，压力档 111−110 的入口平均耗时增加 2.611 秒，96.3% 在入网后、第一次规划调用前累积。原 B02 动态 L3 未触发切换。统一候选的 B03 中，TREE 和 MPC 的汇入耗时在十对种子上完全相同。因而本轮只检验一条具体调速指令的价值及其与驾驶人偏好的关系，不调整出口、车道门槛或安全参数。

**研究问题**　面对不同社会价值取向的主线驾驶人，协同调速何时能创造入口车实际利用的间隙，能否在保护主线权益的同时节省汇入时间？

### 试验口径

- 模拟双向十车道先入后出原型的一个方向，五条主线车道。保持入口 480 辆/h、主线和入口货车占比 50% 和 15%、自动驾驶渗透率 20%。从 B01 使用 4000 辆/h 常规中心工况和 5400 辆/h 压力档的十个开发种子 1761001–1761010。3000 辆/h 原始结果保留。三个群体及两种位置共用种子，不能按独立样本相加。
- 原 111 三项策略全开，保持固定群体先验 C2、B01 的 VORG TREE、IDM、受约束 MOBIL 和五次横移。2.2 只在驾驶人侧改变 S3 采纳概率，控制器不接收隐藏偏好。B03 共同候选的 VCTRL 只用于第 6 节既有日志检查。
- 每个背景分别取第一条远端、近端的获选调速请求，按时间、请求车、目标车排序，入口车 R 为统计窗预约的自动客车，F 为主线人工驾驶后车，P 为前车，可为空。以鼻端为零，x＜−90 m 为远端，x≥−90 m 为近端。只按获选与当前状态选取，未按未来减速、汇入或收益筛选。观察时长、样本规模和停止规则已在本地记录，属于已看过开发数据后的追加实验。
- 保持分支完整运行。撤去分支从相同预约重放，仅删除该秒、该 R 对该 F 的一项提案，允许他车接替和后续重发。{n}/{n} 对干预时刻及此前的逐帧状态哈希相同，R/F/P 和观测相同。此后允许轨迹分化。保持分支同时给两个位置作参照，计算运行次数时只记一次。
- 原口径为预热 600 秒，预约统计窗 [600,2400)，运行到 3000 秒，每车随访 600 秒。L 是入口自动客车预约至完全汇入的截尾均值，Q 是主线直行过 D＋500 m 的小时流量，W 是全预约主线相对冻结自由流时间的非负延误，E 是全部计划驶出车辆的错过比例，未决全部计错过形成上界。Δ 均为前者减后者，时间单位秒，Q 为辆/h，率差为百分点。
- 按种子配对同步重抽 20000 次，随机数 7612026，方括号为双侧 95% 百分位区间。合并三个背景时先在同一种子内等权平均。全零区间只说明这一组观察值相同。所有推断为探索性，没有执行正式多重比较。

## 2　异质性通过哪条路径影响交通

Link2 给人工车生成了隐藏 θ，原 S3 采纳判断却没有使用它。本次在同一背景内给每名人工驾驶人固定偏好。HOMO 统一 22.5°，UNIF 取原预约的连续均匀抽样，BIMODAL 按原随机偏好排序，一半 0°、一半 45°，奇数用种子奇偶决定多一人。三组理论均值相同，但实际样本均值、采纳均值及入选的后车可以不同。

**合成响应假设**　取 g(θ)＝7sinθ−3cosθ，设 S3 消息送达后的采纳概率为 sigmoid[g(θ)−g(22.5°)]。这是基于 T05 算例作的中心化情景，保证同质基准为 50%。它只决定人工后车是否采纳请求，不等于自主让行概率，也不是问卷或实车估计。S1、送达、自动车和原 10 秒随机数规则均不变。20 个同质保持分支逐帧复现 Link2。

{img('world','三种偏好分布下的采纳率和全预约入口耗时')}

*图 1　每个点是一个种子。蓝色为常规，橙色为压力，绿色横线为均值。采纳按同一后车在同一 10 秒随机数段的已送达记录去重。下表采纳率按去重后总数合计，图中为运行等权均值。*

{table('需求 群体 θ均值° θ标准差° 送达单元 采纳率 人工有效调速 L Q W E界限%',world)}

{table('均匀组人工偏好 送达单元 模型预期 观察采纳 调速请求 有效调速',loss)}

按偏好分层的差异用于核对模型是否按设定运行。采纳率与偏好的关系由模型写入，不能据此声称识别了驾驶人的真实 SVO。不同采纳率还会改变后续可接触的车辆及同车请求频率。

{img('world_ci','三组背景之间的配对效果')}

*图 2　保持分支的群体对照，前者减后者。每个区间来自十个共同种子。*

{table('需求 背景对照 Δ采纳率 ΔL ΔQ ΔW ΔE追访',mix)}

**群体背景改变了部分主线指标，未显示稳定汇入收益。** 4000 辆/h 下，三种两两对照的 L 均值差绝对值均小于 0.01 秒。5400 辆/h 下，均匀和双峰组相对同质组的主线直行通过量分别增加 14.2 和 9.0 辆/h，但 L 分别增加 1.000 和 0.248 秒，两个 L 区间都跨零。这里改变的是人工驾驶人的响应环境，C2 控制器保持不变，因此不能把流量变化写成“识别 SVO 后的控制收益”。群体比较包含所有后续状态变化。{int(tot(xx,'same_event'))}/{len(xx)} 个需求、种子和位置组合在三种背景下恰好选到同刻同一 R/F/P。即使标识相同也不保证跨背景状态相同。只有各自背景内保持与撤去的比较才是单请求的同状态反事实。

## 3　实际使用的间隙有多少依赖这条请求

{img('conversion','单请求对照的原车对使用率和发生改变的事件数')}

*图 3　使用指请求车 R 在指定观察窗内对原 F/P 启动真实横移。每对只记一次。形成按相邻车对仍连续时前后动态净距余量同时非负判定，连续 1 秒记为保持。几何和安全仍由执行器复核。*

{table('需求 位置 对数 有效调速 接替 后车变速 全程相同 保持用10 撤去用10 保持用30 撤去用30',flow)}

有效调速按保持分支中指令比跟驰计算更强计。接替指该秒另一请求者仍让同一后车执行调速。后车变速按 0.2 秒后的速度差绝对值大于 0.00001 m/s 计。接替和有效调速可同时发生。全程相同按完整逐帧状态哈希判定。

{table('需求 位置 形成10 保持10 使用10 使用30 最终车对 自身耗时 低速30 他车耗时 L Q W E下界',app)}

*上表为两分支指标发生变化的对数。形成和保持采用 10 秒窗口。未限定时长的最终车对只追至停表。低速30指干预后 30 秒内上游低速车秒。*

**使用率与单条请求的贡献。** 5400 辆/h 的近端组中，保持时 30/30 在 10 秒内使用原车对，撤去后仍为 30/30。远端组则均为 0/30。近端的高使用率可以反映车辆本来就接近汇入位置。此处允许其他请求接替和再发，因此只能说明在现有协调规则下，这一条请求对观测到的使用结果并非必要。

**具体案例**　4000 同质组 1761001，在第 737 秒，M00743 原本已以约 −1.065 m/s² 减速，−0.5 m/s² 请求没有增加制动。在第 759 秒撤去 R00092 的请求后，R00093 接替，M00756 的指令不变。两次试验的全程轨迹均相同。

## 4　从请求车到其他车辆

{table('需求 位置 有接替 无接替且速度未变 无接替且速度变 他车受影响 L下降 L上升',breakdown)}

前三类互斥。全体入口 AP 耗时下降 {sum(float(x['L'])< -1e-8 for x in a)} 对、上升 {sum(float(x['L'])>1e-8 for x in a)} 对，其余为零差。正负方向并存时不能只挑受益案例。

{table('需求 群体 位置 对数 后车变速 使用10改变 请求车耗时差 全预约ΔL 他车受影响对数',effects)}

{img('spill','单条请求对全体入口自动客车耗时的影响')}

*图 4　点为保持减撤去的一对种子差，短横线为均值。正值表示保留该条请求后全体入口 AP 更慢。面板各自定标。*

压力档 1761003 均匀组第 822 秒，R00105 请求 M00957 调速。保留请求使后车在 0.2 秒后速度变化 {float(t['vF2']):+.3f} m/s。两分支均在 824.4 秒向 M00957 与 R00104 之间启动横移。R00105 完全汇入时间差为 {float(t['target_L']):.3f} 秒，另外 {t['other_AP_changed']} 辆入口 AP 的汇入耗时发生变化，合计 {float(t['other_AP_sum']):+.1f} 秒，全预约 L 变化 {float(t['L']):+.3f} 秒。该例用于说明分叉后的系统效应，不用于估计典型影响或证明唯一传播路径。

{table('需求 位置 Δ后车速度 Δ低速车秒 ΔL ΔQ ΔW ΔE识别界 ΔE追访',summary)}

**压力档近端的主要风险是对其他车辆的影响。** 30 对中有 21 对改变其他入口 AP 的耗时。保持相对撤去，平均后车速度下降 0.137 m/s，入口上游 30 秒内低速车秒增加 0.340，主线直行通过量变化 −2.8 辆/h [−5.87, −0.27]。全预约 L 变化 +0.268 秒 [−0.144, +0.936]，其中均匀组 1761004 的单对 L 增加 8.583 秒，涉及另外 32 辆入口 AP。逐一留出种子的均值范围为 −0.041 至 +0.336 秒，方向不稳。极端样本完整保留。这里是小样本、多指标探索，不能据此决定整体取消或推迟 S3。

速度取 t＋0.2 秒。低速车秒按入口 [−400,−90) m 速度低于 5 m/s 的车辆每 0.1 秒累加，窗口 30 秒。完整 10/30 秒、入口待入网队列、前后空间与分车型结果保留在数据表。ΔE 的识别界按两组上下界交叉相减，属于保守范围，不是抽样置信区间。两组未决重合时该范围可能较宽。追访单列，不修改验收。
"""

 md+=f"""
## 5　质量核查与原始窗口

{table('需求 分支 运行数 有标记 原窗未决 追访成功 最终错过 仍未决 自然超时 安全项',outcomes)}

按运行计数，保持分支仅计一次。同一预约车辆可能出现在多种背景和不同分支中，车次不可解读为独立车辆。主运行标记 {ng} 次，合计 {int(tot(e,'n'))} 个未决车次，延长观察后成功 {int(tot(e,'success'))}、错过 {int(tot(e,'miss'))}，尚未判定 {int(tot(e,'unresolved'))}。原停表在网或未入网者按一致到达过程运行至 4500 秒，保留原车辆偏好，新增人工驾驶人另分配。{len(aux)} 条延长轨迹的前 3000 秒均匹配。

主运行的统计窗入口 AP 完成 {int(tot(runs,'n_merge'))}/{int(tot(runs,'n_ap'))} 车次。逐秒核对预约、待入网、在网与离网守恒。主运行在线安全项 {int(tot(runs,'n_safety'))}，未验证项 {int(tot(runs,'n_unverified'))}，自然超时 {int(tot(runs,'n_timeouts'))}，控制器计时峰值 {max(float(x['msmax']) for x in runs):.2f} ms。独立轨迹扫描合计 {int(tot(safety,'scan_checks')):,} 次相邻车关系，最小动态余量 {min(float(x['scan_min_margin']) for x in safety):.3f} m。延长运行扫描及超时异常合计 {int(tot(aux,'fail'))}。只说明本轮模型内的检查结果。

**单独保留的失败尝试。** 5400 辆/h、1761010、均匀组撤去近端请求的首次辅助追访，在 765.4 秒对 R00088 耗时 337.5894 ms。过期建议 +1 被撤销，退路建议为 −1。受执行层限幅及加加速度约束，首帧实测加速度仍为 +0.535 m/s²，不能据名义指令宣称立即减速。765.5 秒起轨迹与主运行不同，车辆于 773.4 秒完全汇入。独立扫描无违规。该失败未用于追访统计，保留原轨迹和日志，原配置复跑匹配后才纳入。此例不在 180 次主运行中。

第一批仿真完成后，配对核验程序错误引用了 source_sha 字段。核对原审计输出后改读存放同一源码摘要的 policy_hash，沿用已落盘原始运行重新核验，并保留错误日志和修正前程序。没有删除样本或修改交通参数。

## 6　第三阶段有多少可能真正改变动作的机会

**先核对信息更新链路。** T05 的离散均匀算例在一次有效让行后，预测从 0.4863 变为 0.6914，接近代价从 5.596 降到 4.160。这是手算参照，并非本次运行的 C3。60 个保持分支中，按同一入口车和同一人工后车、0.2 秒连续调用拆分，得到 {int(tot(base,'same_RF_periods'))} 个连续片段，至少跨 1 秒的 {int(tot(base,'eligible_1s'))} 个，至少跨 2 秒的 {int(tot(base,'eligible_2s'))} 个。未剔除受迫制动和其他约束，片段数量仅表示时长上可能有新增证据。

**再核对控制层的敏感性。** 读取 Link2 B03 的十个 TREE 运行，固定每个实际状态和共同候选。候选代价 C＝C₀＋p(C让−C₀)，实现中 C让≤C₀。让每个候选的人工响应概率独立取遍 [0,1]，对每个候选求最有利代价。若它仍大于所有候选中最低的 C₀，即使把其他候选的响应概率都设为零，它也无法获选。保留相等项和数值不确定项，再检查首步、纵向上限、位置和执行偏置。

{table('检查层次 次数 占非空决策',[[k,v,pct(v,bounds[0])] for k,v in zip(['非空决策','可能改变候选','可能改变首步','可能改变限幅后建议'],bounds)])}

在 {bounds[0]} 次非空决策中，至多 **{bounds[3]} 次（{100*bounds[3]/bounds[0]:.2f}%）** 允许限幅后的首步建议发生变化。这个宽松上限允许同一后车对应的不同候选拥有互不相干的概率，实际可达范围更小或相同。它只针对原状态、共同候选和原代价，不能用于 B01 的分支 TREE，不能直接推断新闭环轨迹上的变化比例，也不代表已经运行 C3。

## 7　阶段结论与移交

**可以确定的范围。** 这轮实验回答了一个具体问题，在已获选调速的决策点，撤掉这一条请求能否改变结果。它保留后续重发和接替，不能用来证明全面停用 S3 或推迟整套策略会带来收益。早、晚两条请求常来自不同驾驶人和交通状态。0.2 秒的速度响应也不等于新间隙出现。当前数据不支持把异质 SVO 或更强交互预测写成已实现的稳定节时贡献。

**建议论文主线。** 保持原题，研究驾驶人异质偏好如何影响采纳、实际减速和可利用间隙，并将其他入口车与主线车辆的代价一起纳入。区分偏好生成假设、能否从观测识别、识别能否改变动作、动作能否带来系统收益。本次只检验了其中部分链路。

**第三阶段交接。** 已校对 30 个群体与种子配对块（4000 辆/h，三种群体、十个种子），INFO 150 行、LAYER 60 行，合计 210 个独立运行号。A、D 两格复用 INFO 的 C2、C3。764001–764010 均未运行。本轮不改变原验收要求，不以追访清零代替首窗合格，也不登记正式验证。

1. 可先做第三阶段离线检查。固定目标后车身份，只使用截至决策时刻的历史。至少 1 秒新证据才更新，受迫制动不更新，换车重置。C4 排除同车、未来与重叠片段，找不到对照时回退 C2 并记录原因。
2. 在同一状态逐级记录有效更新、预测差异、改选、限幅后建议、实发动作和真实横移。将同状态概率敏感性与闭环分叉后的交通影响分开。先确认 B01 分支 TREE 与 B03 共同候选 TREE 哪一版进入对照并冻结，不能混用。
3. 保留既有零容忍判据。L 上界负、Q 下界非负、W 和 E 上界非正，同时核清安全与首窗标记。当前不具备正式放行证据。若预测能变而动作持续不变，报告模型的控制边界，避免依赖反复调阈值。

### 证据索引

运行号、反事实分支、状态前缀、逐事件和逐种子明细见配套证据包。提供原始日志路径、文件摘要、源代码、运行前规则、异常记录及第三阶段未执行清单。原始逐帧文件留在本机。两版历史结果各自冻结，本轮独立记录。
"""
 css="""body{font-family:'Microsoft YaHei','Noto Sans SC',sans-serif;color:#18364b;margin:0;background:#edf3f6;line-height:1.8}main{max-width:1160px;margin:20px auto;padding:4.5%;background:white;border-top:7px solid #007d73}h1{font-size:1.9em;line-height:1.35}h2{color:#07655f;border-top:2px solid #d2e6e6;padding-top:1em;margin-top:2.5em;font-size:1.38em}blockquote{border-left:4px solid #007d73;background:#ebf7f6;padding:.6em 1.3em;margin:1.5em 0}img{display:block;width:100%}section{overflow-x:auto;margin:1.2em 0}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th{color:white;background:#214867}td,th{padding:7px 8px;border-bottom:1px solid #d5e1e9;white-space:nowrap;text-align:right}td:first-child,th:first-child{text-align:left}tr:nth-child(even){background:#f3f8fa}em{color:#456276;font-style:normal;font-size:14px}li{margin-bottom:.65em}@media print{body{font-size:10pt;background:white}main{margin:0;padding:0}th,td{white-space:normal;padding:3pt;font-size:7pt}th{color:black;background:white}section{overflow:visible}tr,img{break-inside:avoid}h2,h3{break-after:avoid}}"""
 body=markdown.markdown(md,extensions=['tables']).replace('<table>','<section><table>').replace('</table>','</table></section>')
 html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>十车道 · 第二阶段收尾与第三阶段衔接</title><style>'+css+'</style><main>'+body+'</main></html>'
 soup=BeautifulSoup(html,'html.parser')
 assert len(soup.find_all('img'))==4 and len(soup.find_all('table'))==11
 assert all(len(row.find_all(['td','th']))==len(table.find_all('th')) for table in soup.find_all('table') for row in table.find_all('tr'))
 print('verified',len(soup.find_all('table')),len(soup.find_all('img')))
 (o/'十车道_第二阶段2.2收尾与第三阶段衔接.html').write_text(html,encoding='utf8')
 (out/'report.md').write_text(md,encoding='utf8')
if __name__=='__main__':make()



