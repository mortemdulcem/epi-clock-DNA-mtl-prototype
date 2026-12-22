import numpy as np, pandas as pd, csv, json, os, sys, time
import run2, calib

import os
DATA_DIR = os.environ.get("EPICLOCK_DATA_DIR", "data/emtab11445")

N=int(sys.argv[1]); OUT='res2/EMTAB11445_null.json'
U = DATA_DIR.rstrip('/') + '/'
ids=[];V=[]
for i in range(11):
    f=f'{U}ck_{i:03d}'; V.append(np.load(f+'.npy')); ids+=open(f+'.ids').read().split('\n')
V=np.vstack(V); ids=np.asarray(ids)
keep=np.char.startswith(ids.astype(str),'cg'); V=V[keep]; ids=ids[keep]
hdr=open(os.path.join(DATA_DIR, 's11445.txt')).readline().rstrip('\n').split('\t')[1:]
rows=list(csv.reader(open(os.path.join(DATA_DIR, 'E-MTAB-11445.sdrf')),delimiter='\t')); h=rows[0]
ix={n:i for i,n in enumerate(h)}; meta={r[ix['Source Name']]:r for r in rows[1:]}
smk=[meta[c][ix['characteristics[smoking]']].strip() for c in hdr]
y=np.array([np.nan if s=='' else (0.0 if s=='none' else 1.0) for s in smk]); ok=~np.isnan(y)
V=V[:,ok]
w=np.where(ok)[0]
mm=pd.DataFrame({'gsm':[hdr[i] for i in w],
                 'age':[meta[hdr[i]][ix['Characteristics[age]']].strip() for i in w],
                 'sex':[meta[hdr[i]][ix['Characteristics[sex]']].strip() for i in w]})
yy=pd.Series(y[ok],index=mm.index)
c=dict(key='E-MTAB-11445',sub='Tobacco',tissue='Saliva',cov=['age','sex'])
bad=np.isnan(V).mean(1)>0.1; V=V[~bad]; ids=ids[~bad]
rm=np.nanmean(V,1); ii=np.where(np.isnan(V)); V[ii]=rm[ii[0]]
st=json.load(open(OUT)) if os.path.exists(OUT) else {'counts':[],'lams':[]}
done=len(st['counts'])
calib.rng=np.random.default_rng(1000+done)
t0=time.time()
while len(st['counts'])<N and time.time()-t0 < 480:
    n,l=calib.run_once(V,ids,mm,yy,c,perm=True)
    st['counts'].append(int(n)); st['lams'].append(round(float(l),3))
    json.dump(st,open(OUT,'w'))
    print(f"perm {len(st['counts'])}/{N}: {n}  ({time.time()-t0:.0f}s)",flush=True)
print('TOTAL DONE',len(st['counts']))
