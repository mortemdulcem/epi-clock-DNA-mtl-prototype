import numpy as np,pandas as pd,sys,json
import run2, cfg
from scipy import stats
from statsmodels.stats.multitest import multipletests
rng=np.random.default_rng(0)
CELLS=None
def set_cells(df):
    global CELLS; CELLS=df
def prep_M(V):
    ismv=np.nanmax(V)>1.5 or np.nanmin(V)<-0.5
    if ismv: return V.astype('float32',copy=False)
    M=np.empty(V.shape,dtype='float32')
    for a in range(0,len(V),50000):
        b=np.clip(V[a:a+50000].astype('float32'),1e-3,1-1e-3)
        M[a:a+50000]=np.log2(b/(1-b))
    return M

def run_once(V,ids,mm,yy,c,perm=False,groups=None,M=None):
    yv=np.asarray(yy,float).copy()
    if perm:
        if groups is not None:
            ug=np.unique(groups); lab={g:yv[groups==g][0] for g in ug}
            pm=dict(zip(ug,rng.permutation(ug))); yv=np.array([lab[pm[g]] for g in groups])
        else: yv=rng.permutation(yv)
    if M is None: M=prep_M(V)
    X=run2.drop_collinear(run2.design(mm,pd.Series(yv,index=mm.index),c['cov'],c.get('fe',False)))
    import os as _os
    _cf=_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'res2',(c.get('key') or '')+'_cells.csv')
    if CELLS is not None:
        cc=CELLS.copy(); cc.index=X.index
        cc=cc.loc[:,cc.std()>0.005]
        if cc.shape[1]>1: cc=cc.iloc[:,:-1]
        X=run2.drop_collinear(pd.concat([X,cc.add_prefix('cell_')],axis=1))
    Xv=X.values.astype(float); H=Xv@np.linalg.pinv(Xv.T@Xv)@Xv.T
    var=M.var(1); top=np.argsort(-var)[:20000]
    Rm=M[top].T.astype('float64'); Rm=Rm-H@Rm
    k=int(min(5,max(0,len(mm)//12)))
    if k>0 and len(mm)>X.shape[1]+k+3:
        Rz=(Rm-Rm.mean(0))/(Rm.std(0)+1e-9); U,S,_=np.linalg.svd(Rz,full_matrices=False)
        X=run2.drop_collinear(pd.concat([X,pd.DataFrame(U[:,:k]*S[:k],index=X.index,columns=[f'PC{i+1}' for i in range(k)])],axis=1))
    Xv=X.values.astype(float); XtXi=np.linalg.pinv(Xv.T@Xv); dof=len(mm)-Xv.shape[1]
    P=[]
    for a in range(0,len(ids),50000):
        Mc=M[a:a+50000].astype('float64'); bh=XtXi@Xv.T@Mc.T; r=Mc.T-Xv@bh; s2=(r**2).sum(0)/dof
        t=bh[1]/np.sqrt(s2*XtXi[1,1]); P.append(2*stats.t.sf(np.abs(t),dof))
    p=np.concatenate(P); q=multipletests(p,method='fdr_bh')[1]
    return int((q<0.05).sum()), float(np.median(stats.chi2.ppf(1-np.clip(p,1e-300,1),1))/0.4549)
if __name__=='__main__':
    key=sys.argv[1]; NP=int(sys.argv[2]) if len(sys.argv)>2 else 10
    import ml2
    df,mm,yy=ml2.matrix(key)
    V=df.values.astype('float32'); ids=np.asarray(df.index)
    c=cfg.C[key]
    obs=run_once(V,ids,mm,yy,c)
    print(key,'observed FDR<0.05:',obs[0],'lambda',round(obs[1],2),flush=True)
    null=[run_once(V,ids,mm,yy,c,perm=True) for _ in range(NP)]
    n=[x[0] for x in null]; l=[x[1] for x in null]
    print(key,'null counts',n,flush=True)
    json.dump(dict(key=key,observed=obs[0],obs_lambda=obs[1],null_counts=n,null_lambda=[round(x,2) for x in l],
                   null_median=float(np.median(n)),null_max=int(max(n)),n_perm=NP),open(f'res2/{key}_calib.json','w'))
