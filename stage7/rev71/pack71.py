"""Create flat, redacted archives. No FCD, machines, third-party source or measured personal data."""
from scan71 import *
import zipfile,hashlib
from handoff62 import pack
from config62 import encode,sha
import xml.etree.ElementTree as ET

def build(work,dst,local):
    dst.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(dst/'local.zip','x') as z:
        pack(z,'local.csv',(local/'local.csv').read_bytes())
    for part in ['grid','net','supply']:
        root=work/('s71'+part)
        if part=='net': (dst/'config.json').write_bytes((root/'config.json').read_bytes())
        for d in sorted((root/'audit').glob('scan*')):
            src=root/d.name
            with zipfile.ZipFile(dst/(d.name+'.zip'),'x') as z:
                for p in sorted(d.glob('*')):
                    pack(z,p.name,p.read_bytes())
                pack(z,'diag.json',(work/'s71diag'/(d.name+'.json')).read_bytes())
                raw=next(src.glob('v53_step/*/collisions.xml'))
                pack(z,'collisions.json',encode([x.attrib for x in ET.parse(raw).findall('collision')]))
                if part=='supply': continue
                for k in ('manifest.json','handoff.json','times.json'):
                    pack(z,k,(src/k).read_bytes())
                pack(z,'checks.json',encode(dict(queue_changes=len(validate_queue(src)),
                    cycles=sha((src/'cycles.gz').read_bytes()),actions=sha((src/'actions.json').read_bytes()))))
                log=[{k:r.get(k) for k in ('n','id','rear','pair','prior','prob','scores','chosen','action','target','actual')}
                    for r in read(src/'actions.json') if 'chosen' in r]
                pack(z,'approach.json',encode(log))

if __name__=='__main__':
    build(*map(Path,sys.argv[1:4]))
