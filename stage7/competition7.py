"""Follow-up sensitivity analysis. Same seeds, place the lead vehicle 60 m ahead in all cells."""
from local7 import simulate,table,Path,sys
from concurrent.futures import ProcessPoolExecutor

def paired(seed):
    return [simulate(seed,'B5',format(i,'03b'),roomy=True)[0] for i in range(8)]

if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool:
        x=[r for batch in pool.map(paired,range(710000,710032)) for r in batch]
    table(Path(sys.argv[1])/'roomy.csv',x)
    for cut in ('0','1'):
        print(cut,[(k,sum(r[k] for r in x if r['stratum'][-1]==cut)) for k in
               ('merged','overlap','ego_hit','mismatch','rejected')])
