"""Build isolated SUMO cases. Run from this directory with Python 3.12+."""
from pathlib import Path
import csv,random,subprocess,json,sys,concurrent.futures as cf
P=json.loads(Path('protocol.json').read_text(encoding='utf8'))
DT=P['dt']
def table(f,head,rows):
    with open(f,'w',encoding='utf-8-sig',newline='') as o:
        c=csv.writer(o); c.writerow(head.split());c.writerows(rows)
def rows(f):
    with open(f,encoding='utf-8-sig') as o:return list(csv.DictReader(o))
def put(p,s):p.write_text(s+'\n',encoding='utf8')
