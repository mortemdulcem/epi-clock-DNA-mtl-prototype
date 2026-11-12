import os,sys,json,time
import numpy as np
import cfg, ml2, calib
key=sys.argv[1]; TARGET=int(sys.argv[2]); BUDGET=float(sys.argv[3])
f=f'res2/{key}_calibN.json'
st=json.load(open(f)) if os.path.exists(f) else {}
t0=time.time()
cv=f'cache_{key}.npy'; ci=f'cache_{key}_ids.npy'
if os.path.exists(cv):
    V=np.load(cv,mmap_mode='r'); ids=np.load(ci,allow_pickle=True)
    import pandas as pd
    m=pd.read_csv(f"meta/{cfg.C[key].get('gse',key)}.csv",dtype=str)
    yv=cfg.C[key]['label'](m); m=m[yv.notna()].copy(); yv=yv[yv.notna()]
    mm=m.loc[np.load(f'cache_{key}_idx.npy',allow_pickle=True)]; yy=np.asarray(yv.loc[mm.index],float)
    V=np.array(V,dtype='float32',copy=True)
    if np.isnan(V).any():
        rm=np.nanmean(V,1); ii=np.where(np.isnan(V)); V[ii]=rm[ii[0]].astype('float32')
    if np.nanmax(V)>1.5 or np.nanmin(V)<-0.5:
        for a in range(0,len(V),50000): V[a:a+50000]=(1/(1+2**(-V[a:a+50000]))).astype('float32')
else:
    import numpy as _np
    want=None
    _p=f'res2/{key}.npz'
    if os.path.exists(_p): want=set(_np.load(_p,allow_pickle=True)['ids'].tolist())
    try:
        V,ids,mm,yy=ml2.matrix(key,raw=True,want=want)
    except IndexError:
        V,ids,mm,yy=ml2.matrix(key,raw=True)
    np.save(cv,V); np.save(ci,ids,allow_pickle=True); np.save(f'cache_{key}_idx.npy',np.asarray(mm.index),allow_pickle=True)
c=cfg.C[key]
import os as _os
_cf=f'res2/{key}_cells.csv'
if _os.path.exists(_cf):
    import pandas as _pd
    _cells=_pd.read_csv(_cf,index_col=0)
    _cells=_cells.reindex([str(g) for g in mm.gsm])
    calib.set_cells(_cells)
    print('hucre kovaryati eklendi:',_cells.shape,flush=True)
else:
    calib.set_cells(None)
groups=None
if c.get('fe'):
    g=[x for x in ('subject','participant','patient','individual') if x in mm.columns]
    if g: groups=mm[g[0]].values
M=calib.prep_M(V)
if 'observed' not in st:
    o=calib.run_once(V,ids,mm,yy,c,M=M)
    st['key']=key; st['observed']=o[0]; st['obs_lambda']=o[1]; st['null_counts']=[]
    json.dump(st,open(f,'w'))
load=time.time()-t0
while len(st['null_counts'])<TARGET and (time.time()-t0)<BUDGET:
    r=calib.run_once(V,ids,mm,yy,c,perm=True,groups=groups,M=M)
    st['null_counts'].append(r[0]); json.dump(st,open(f,'w'))
n=st['null_counts']
print(f"{key} perms={len(n)}/{TARGET} obs={st['observed']} nullmax={max(n) if n else '-'} nullmed={np.median(n) if n else '-'} load={load:.0f}s elapsed={time.time()-t0:.0f}s",flush=True)
