from pathlib import Path
import sys
tag=sys.argv[1]
s=Path('../closing/step.cs').read_text(encoding='utf-8-sig')
if tag=='A':
 s=s.replace('a.l==2?11:13','a.l==4?9:a.l==2?11:13').replace('a.l==2?10:12','a.l==4?8:a.l==2?10:12')
elif tag=='B':
 s=s.replace('if(b!=null&&b.to<0&&a.x-b.x<110', '''// Only request yielding when a front slot is forming. Do not keep pressing L3 while side-by-side.
  bool nearSlot=a.l!=4||f==null||Gap(a,f)>0&&a.v<=f.v+3;
  if(nearSlot&&b!=null&&b.to<0&&a.x-b.x<110''')
elif tag!='base':raise ValueError(tag)
Path('step.cs').write_text(s,encoding='utf8')
Path('variant_'+tag+'.cs').write_text(s,encoding='utf8')
