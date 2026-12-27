from pathlib import Path
p=Path('report22.py');s=p.read_text()
assert ' flow=[]' in s
s=s.replace(' flow=[]',' breakdown=[]\n flow=[]').replace('   flow.append','''   b0=fil(z,takeover='1');b1=fil(z,takeover='0',physical='0');b2=fil(z,takeover='0',physical='1')
   assert len(b0)+len(b1)+len(b2)==len(z)
   breakdown.append([q,fmt[k],len(b0),len(b1),len(b2),count(z,'affected_others'),sum(float(x['L'])< -1e-8 for x in z),sum(float(x['L'])>1e-8 for x in z)])
   flow.append''').replace('## 4　从请求车到其他车辆','''## 4　从请求车到其他车辆

{table('需求 位置 有接替 无接替且速度未变 无接替且速度变 他车受影响 L下降 L上升',breakdown)}

前三类互斥。全体入口 AP 耗时下降 {sum(float(x['L'])< -1e-8 for x in a)} 对、上升 {sum(float(x['L'])>1e-8 for x in a)} 对，其余为零差。正负方向并存时不能只挑受益案例。''')
s=s.replace('全预约入口 AP 耗时下降','全体入口 AP 耗时下降').replace('有效限速','有效调速')
p.write_text(s)

