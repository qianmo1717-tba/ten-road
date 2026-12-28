"""Verify published BASE records, without extracting files or requiring PyTorch."""
import io,hashlib,csv,zipfile,json,statistics,math
from pathlib import Path
if not __debug__:raise RuntimeError('Assertions required')
p=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def rows(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
data=b''.join((p/('base_765001.zip.%03d'%i)).read_bytes() for i in range(1,13))
assert sha(data)=='6213b32fb6b5367b8bee77e2cb1f9684a68e5b5bc17e7b5f9375e2487099ee8c'
inv={x['file']:x for x in rows((p/'base_inventory.csv').read_bytes())}
ref={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in rows((p.parents[1]/'v22/reference.csv').read_bytes())}
with zipfile.ZipFile(io.BytesIO(data)) as z:
    assert z.testzip() is None and set(z.namelist())=={k for k,v in inv.items() if v['included']=='1'}
    for k in z.namelist():
        b=z.read(k)
        assert sha(b)==inv[k]['sha256'] and len(b)==int(inv[k]['bytes'])
    assert z.read('base.csv')==(p/'base.csv').read_bytes()
    base=rows(z.read('base.csv'))
    assert len(base)==2 and len({x['input_hash'] for x in base})==1
    for row,g in zip(base,('S000','S111')):
        def read(k):return rows(z.read(g+'/'+k+'.csv'))
        cfg=json.loads(z.read(g+'/config.json'))
        assert cfg['run_id']==row['run_id'] and cfg['strategy']==g and cfg['phase']=='DEV'
        assert row['states']==inv[g+'/states.bin']['sha256'] and row['input_hash']==sha(z.read('5400_765001_480.csv'))
        stat=read('stat')[0];extra=read('extra')[0]
        assert not read('rollback') and not read('events') and read('inference')
        assert int(extra['frames'])==30000 and float(stat['time'])==3000 and float(stat['peak_ms'])<=200
        assert all(float(stat[k])==0 for k in 'events stationary terminal_s gap body illegal brake jerk solid taper timeout collide teleport orphan'.split())
        assert all(int(extra[k])==0 for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper'.split())
        cars=read('cars')
        assert len(cars)==len({x['id'] for x in cars})==int(row['reserved'])
        nose={x['id']:float(x['t']) for x in read('extra_nose')}
        obs=[x for x in cars if 600<=float(x['request'])<2400]
        exits=[x for x in obs if x['dest']=='X']
        assert all(0<=nose[x['id']]-float(x['request'])<=600 for x in exits)
        ap=[float(x['merge'])-float(x['request']) for x in obs if x['src']!='M' and x['type']=='AP']
        assert len(ap)==int(row['n_ap']) and all(0<=v<=600 for v in ap)
        delays=[]
        for x in obs:
            if x['src']!='M':continue
            t=float(x['pass']) if x['dest']!='X' else float(x['arrival']) if int(x['exited']) else -1
            duration=t-float(x['request'])
            delays.append(max(0,(duration if 0<=duration<=600 else 600)-ref[x['type'],x['dest'],x['source_lane']]))
        q=sum(2 for x in cars if x['src']=='M' and x['dest']!='X' and 600<=float(x['pass'])<2400)
        for k,v in dict(L=statistics.mean(ap),Q=q,W=statistics.mean(delays),E=100*sum(int(x['exited'])==0 for x in exits)/len(exits)).items():
            assert math.isclose(float(row[k]),v,abs_tol=1e-8),k
        print(g,'OK',len(cars),len(exits),q)
