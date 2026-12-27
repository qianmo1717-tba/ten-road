import os,subprocess
from pathlib import Path
Path('model').mkdir(exist_ok=True)
for name in ['step','check']:
 subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/warn:0','/o+','/platform:x64','/out:model/'+name+'.exe',name+'.cs'],check=True)
