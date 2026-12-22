import numpy as np, pandas as pd, csv, json, sys
from scipy import stats
from statsmodels.stats.multitest import multipletests
import run2, calib

import os
DATA_DIR = os.environ.get("EPICLOCK_DATA_DIR", "data/emtab11445")

U = DATA_DIR.rstrip('/') + '/'
ids=[];V=[]
for i in range(11):
    f=f'{U}ck_{i:03d}'
    V.append(np.load(f+'.npy')); ids+=open(f+'.ids').read().split('\n')
V=np.vstack(V); ids=np.asarray(ids)
assert V.shape[0]==len(ids), (V.shape,len(ids))
keep=np.char.startswith(ids.astype(str),'cg')
V=V[keep]; ids=ids[keep]
print('matrix',V.shape,flush=True)
# ---- meta
hdr=open(os.path.join(DATA_DIR, 's11445.txt')).readline().rstrip('\n').split('\t')[1:]
rows=list(csv.reader(open(os.path.join(DATA_DIR, 'E-MTAB-11445.sdrf')),delimiter='\t')); h=rows[0]
ix={n:i for i,n in enumerate(h)}
meta={r[ix['Source Name']]:r for r in rows[1:]}
smk=[meta[c][ix['characteristics[smoking]']].strip() for c in hdr]
age=[meta[c][ix['Characteristics[age]']].strip() for c in hdr]
sex=[meta[c][ix['Characteristics[sex]']].strip() for c in hdr]
y=np.array([np.nan if s=='' else (0.0 if s=='none' else 1.0) for s in smk])
ok=~np.isnan(y)
print('samples used',ok.sum(),'ever',int(np.nansum(y)),'never',int((y[ok]==0).sum()),flush=True)
V=V[:,ok]
mm=pd.DataFrame({'gsm':[hdr[i] for i in np.where(ok)[0]],
                 'age':[age[i] for i in np.where(ok)[0]],
                 'sex':[sex[i] for i in np.where(ok)[0]]})
yy=pd.Series(y[ok],index=mm.index)
c=dict(key='E-MTAB-11445',sub='Tobacco',tissue='Saliva',cov=['age','sex'])
# ---- probe QC identical to run2.analyse
bad=np.isnan(V).mean(1)>0.1
V=V[~bad]; ids=ids[~bad]
rm=np.nanmean(V,1); ii=np.where(np.isnan(V)); V[ii]=rm[ii[0]]
print('after QC',V.shape,flush=True)
ismv=np.nanmax(V)>1.5 or np.nanmin(V)<-0.5
print('detected as M-values:',bool(ismv),flush=True)
obs,lam=calib.run_once(V,ids,mm,yy,c)
print('OBSERVED FDR<0.05:',obs,'lambda',round(lam,3),flush=True)
# ---- full statistics as in run2.analyse
def tob(a): a=a.astype('float64'); return 1/(1+2**(-a))
X=run2.drop_collinear(run2.design(mm,yy,c['cov'],False))
Xv=X.values.astype(float); H=Xv@np.linalg.pinv(Xv.T@Xv)@Xv.T
var=V.var(1); top=np.argsort(-var)[:20000]
Rm=V[top].T.astype('float64'); Rm=Rm-H@Rm
k=int(min(5,max(0,len(mm)//12)))
Rz=(Rm-Rm.mean(0))/(Rm.std(0)+1e-9); U_,S,_=np.linalg.svd(Rz,full_matrices=False)
X=run2.drop_collinear(pd.concat([X,pd.DataFrame(U_[:,:k]*S[:k],index=X.index,columns=[f'PC{i+1}' for i in range(k)])],axis=1))
Xv=X.values.astype(float); XtXi=np.linalg.pinv(Xv.T@Xv); dof=len(mm)-Xv.shape[1]
yv=yy.values; m1=yv==1; m0=yv==0
EFF=[];SE=[];DB=[]
for a in range(0,len(ids),50000):
    Mc=V[a:a+50000].astype('float64'); Bc=tob(V[a:a+50000])
    bh=XtXi@Xv.T@Mc.T; r=Mc.T-Xv@bh; s2=(r**2).sum(0)/dof
    EFF.append(bh[1]); SE.append(np.sqrt(s2*XtXi[1,1]))
    DB.append(Bc[:,m1].mean(1)-Bc[:,m0].mean(1)); del Mc,Bc
eff=np.concatenate(EFF); se=np.concatenate(SE); dbeta=np.concatenate(DB)
t=eff/se; p=2*stats.t.sf(np.abs(t),dof); q=multipletests(p,method='fdr_bh')[1]
idl=list(ids)
res=dict(key='E-MTAB-11445',sub='Tobacco',tissue='Saliva',platform='EPIC',
  n_exposed=int(m1.sum()),n_control=int(m0.sum()),n_cov_known=int(X.shape[1]-2-k),n_pc=int(k),
  n_cpg=int(len(p)),fdr05=int((q<0.05).sum()),fdr05_db05=int(((q<0.05)&(np.abs(dbeta)>0.05)).sum()),
  lambda_gc=float(np.median(stats.chi2.ppf(1-np.clip(p,1e-300,1),1))/0.4549),
  max_abs_dbeta=float(np.nanmax(np.abs(dbeta))),
  ahrr_t=float(t[idl.index('cg05575921')]) if 'cg05575921' in set(ids) else None,
  ahrr_db=float(dbeta[idl.index('cg05575921')]) if 'cg05575921' in set(ids) else None)
print(json.dumps(res,indent=1),flush=True)
np.savez_compressed('res2/EMTAB11445.npz',p=p.astype('float32'),t=t.astype('float32'),
   eff=eff.astype('float32'),se=se.astype('float32'),dbeta=dbeta.astype('float32'),ids=ids)
mm.to_csv('res2/EMTAB11445_meta.csv',index=False)
json.dump(res,open('res2/EMTAB11445.json','w'),indent=1)
print('DONE')
