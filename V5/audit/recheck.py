from pathlib import Path as P
import sys,shutil,subprocess,concurrent.futures as cf,os
src=P(os.environ.get('V5_ROOT',r'.'))
def one(d):
 out=P('runs')/d.name
 out.mkdir(parents=True,exist_ok=True)
 for f in ['track.xml.gz','demand.csv','flow.rou.xml','trips.xml']:shutil.copyfile(d/f,out/f)
 subprocess.run([sys.executable,'-B','audit.py',d.name],check=True)
 (out/'track.xml.gz').unlink()
if __name__=='__main__':
 ds=sorted((src/'V5_20seeds').glob('*_N_*'))
 assert len(ds)==60
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(one,ds))
