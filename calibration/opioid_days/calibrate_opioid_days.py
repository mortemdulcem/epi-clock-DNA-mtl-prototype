
import gzip, re, json, urllib.request, numpy as np, pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
acc="GSE151485"; fn=f"{acc}_series_matrix.txt.gz"
urllib.request.urlretrieve(f"https://ftp.ncbi.nlm.nih.gov/geo/series/GSE151nnn/{acc}/matrix/{fn}", fn)
ch=[]; gsm=None; skip=0
with gzip.open(fn,"rt",encoding="utf8",errors="replace") as f:
    for i,l in enumerate(f):
        if l.startswith("!Sample_geo_accession"): gsm=[x.strip('"') for x in l.rstrip("\n").split("\t")[1:]]
        if l.startswith("!Sample_characteristics_ch1"): ch.append([x.strip('"') for x in l.rstrip("\n").split("\t")[1:]])
        if l.startswith("!series_matrix_table_begin"): skip=i+1; break
def fld(p):
    for v in ch:
        if v and v[0].lower().startswith(p): return [x.split(":",1)[1].strip() if ":" in x else "" for x in v]
pid=fld("person id"); days=pd.to_numeric(pd.Series(fld("number of days")),errors="coerce").values
mme=pd.to_numeric(pd.Series(fld("cumulative opioid")),errors="coerce").values; age=pd.to_numeric(pd.Series(fld("age")),errors="coerce").values
df=pd.read_csv(fn,sep="\t",skiprows=skip,index_col=0,comment="!",low_memory=False).apply(pd.to_numeric,errors="coerce").dropna()
print("matris:",df.shape,"| sütun GSM mi:",str(df.columns[0]).startswith("GSM"))
df=df[gsm]; X=df.values.T.astype(np.float32)
res={}
for name,y0 in [("days",days),("mme",mme)]:
    ok=np.isfinite(y0); Xk=X[ok]; y=np.log1p(y0[ok]); g=np.array(pid)[ok]; n=len(y)
    print(f"\n[{name}] n={n} kişi={len(set(g))} aralık {np.nanmin(y0[ok])}-{np.nanmax(y0[ok])} sıfır={int((y0[ok]==0).sum())}")
    def fp(Xtr,ytr,Xte,K,a):
        Xc=Xtr-Xtr.mean(0); yc=ytr-ytr.mean(); den=np.sqrt((Xc**2).sum(0))*np.sqrt((yc**2).sum()); den[den==0]=np.inf
        sel=np.argsort(-np.abs((Xc*yc[:,None]).sum(0)/den))[:K]
        return Ridge(alpha=a).fit(Xtr[:,sel].astype(np.float64),ytr).predict(Xte[:,sel].astype(np.float64))
    GRID=[(K,a) for K in (200,1000,5000) for a in (10.0,100.0,1000.0)]
    outer=GroupKFold(5); pred=np.zeros(n)
    for tr,te in outer.split(Xk,y,g):
        best,bs=None,-9
        for K,a in GRID:
            ip=np.zeros(len(tr))
            for itr,ite in GroupKFold(4).split(Xk[tr],y[tr],g[tr]): ip[ite]=fp(Xk[tr][itr],y[tr][itr],Xk[tr][ite],K,a)
            sc=stats.pearsonr(ip,y[tr])[0] if np.std(ip)>0 else -9
            if sc>bs: best,bs=(K,a),sc
        pred[te]=fp(Xk[tr],y[tr],Xk[te],*best)
    r=float(stats.pearsonr(pred,y)[0]); mae=float(np.mean(np.abs(pred-y))); base=float(np.mean(np.abs(y-np.median(y))))
    # permütasyon: kişi içi etiket yapısını koruyarak, sabit en sık konfigürasyon (K=1000,a=100)
    rng=np.random.default_rng(1); NP=100; pr=np.zeros(NP)
    for b in range(NP):
        yp=rng.permutation(y); pp=np.zeros(n)
        for tr,te in GroupKFold(5).split(Xk,yp,g): pp[te]=fp(Xk[tr],yp[tr],Xk[te],1000,100.0)
        pr[b]=stats.pearsonr(pp,yp)[0]
    po=np.zeros(n)
    for tr,te in GroupKFold(5).split(Xk,y,g): po[te]=fp(Xk[tr],y[tr],Xk[te],1000,100.0)
    ro=float(stats.pearsonr(po,y)[0]); p=float((np.sum(pr>=ro)+1)/(NP+1))
    ra=float(stats.spearmanr(age[ok],y0[ok])[0])
    res[name]=dict(n=n,persons=len(set(g)),nested_r_log=r,mae_log=mae,base_mae_log=base,fixed_r=ro,perm_mean=float(pr.mean()),perm_q95=float(np.percentile(pr,95)),p=p,age_rho=ra)
    print(res[name], flush=True)
json.dump(res,open("calibration_GSE151485.json","w"),indent=1); print("tamam")
