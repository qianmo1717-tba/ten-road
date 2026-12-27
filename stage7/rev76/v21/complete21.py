from pathlib import Path
import sys,subprocess,time
def run(*args):
 print('START',args,flush=True)
 subprocess.run([sys.executable,'-B','-u',*args],check=True)
def wait(f):
 while not Path('results',f+'.csv').exists():time.sleep(5)
 time.sleep(2)
if __name__=='__main__':
 wait('v21_results')
 import inventory
 orig=inventory.folders
 inventory.folders=[k for k in orig if k not in ('buffer','side')]
 inventory.scan()
 wait('new_pooled');wait('link2_prefix')
 inventory.folders=orig;inventory.scan()
 run('cross21.py')
 run('insight.py','new')
 run('display21.py')
 run('report21.py')
 run('package21.py')

