from batch import *
with cf.ThreadPoolExecutor(max_workers=5) as ex:
 jobs=[ex.submit(go,sys.argv[1]+'_'+str(i),'diag',q,s,480,a,h,t) for i,(q,s,a,h,t) in enumerate([(3000,760101,'000',.1,300),(3000,760101,'000',.05,300),(3000,760101,'111',.1,300),(3000,760101,'111',.05,300),(5400,760101,'000',.1,600),(4000,760101,'111',.1,600)])]
 for j in jobs:j.result()
