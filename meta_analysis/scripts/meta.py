import numpy as np,pandas as pd,json,glob,sys
from scipy import stats
from statsmodels.stats.multitest import multipletests
def load(k):
    z=np.load(f'res2/{k}.npz',allow_pickle=True)
    return pd.DataFrame({'eff':z['eff'],'se':z['se'],'dbeta':z['dbeta']},index=z['ids'])
def meta(keys,mink=3):
    D={k:load(k) for k in keys}
    cnt=pd.Series(0,dtype=int)
    idx=None
    for k,v in D.items():
        v=v[np.isfinite(v.se)&(v.se>0)]
        D[k]=v
        idx=set(v.index) if idx is None else idx
    allidx=sorted(set().union(*[set(v.index) for v in D.values()]))
    E=pd.DataFrame(index=allidx); S=pd.DataFrame(index=allidx)
    for k,v in D.items():
        E[k]=v.eff.reindex(allidx); S[k]=v.se.reindex(allidx)
    W=1/S**2
    n=E.notna().sum(1)
    fe=(E*W).sum(1)/W.sum(1); fese=np.sqrt(1/W.sum(1))
    Q=(W*(E.sub(fe,axis=0))**2).sum(1); df=n-1
    tau2=np.maximum(0,(Q-df)/(W.sum(1)-(W**2).sum(1)/W.sum(1)))
    I2=np.where(Q>0,np.maximum(0,(Q-df)/Q)*100,0)
    Wr=1/(S**2+np.sqrt(tau2).values[:,None]**2)
    re=(E*Wr).sum(1)/Wr.sum(1); rese=np.sqrt(1/Wr.sum(1))
    z=re/rese; p=2*stats.norm.sf(np.abs(z))
    out=pd.DataFrame({'k':n,'fe':fe,'fe_se':fese,'re':re,'re_se':rese,'z':z,'p':p,'I2':I2})
    out['dir_consistent']=(np.sign(E).eq(np.sign(re),axis=0)&E.notna()).sum(1)
    out=out[out.k>=mink]
    out['q']=multipletests(out.p,method='fdr_bh')[1]
    return out.sort_values('p'),E,S
if __name__=='__main__':
    R=pd.DataFrame([json.load(open(f)) for f in glob.glob('res2/*.json')])
    print(len(R),'contrasts available')
