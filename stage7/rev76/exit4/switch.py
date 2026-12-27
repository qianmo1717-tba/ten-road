from pathlib import Path
s=Path('../closing/step.cs').read_text(encoding='utf-8-sig')
for a,b in [('static bool arm;', 'static bool s1,s2,s3;'),('why=!arm?', 'why=!s2?'),('if(arm&&mode','if(s2&&mode'),('if(arm&&a.x','if(s3&&a.x'),('guided=arm&&','guided=s1&&'),('issue=arm&&','issue=s1&&'),('arm=args[5]=="111";','''string bits=args[5];
  if(bits.Length!=3||bits.Trim('0','1').Length!=0)throw new ArgumentException("expected three binary switches");
  s1=bits[0]=='1';s2=bits[1]=='1';s3=bits[2]=='1';''')]:
 assert s.count(a)==1,a
 s=s.replace(a,b)
Path('step.cs').write_text(s,encoding='utf8')
