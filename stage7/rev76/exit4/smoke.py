from batch import *
import engine
def run_arm(i):
 b=f'{i:03b}';d=go(b,'smoke',4000,760101,480,b,.1,3000)
 subprocess.run(['model/deep.exe',str(d)],check=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(run_arm,[1,2,3,4,5,6]))
