import numpy as np,pandas as pd,subprocess,re,json,sys,os
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score, accuracy_score, recall_score, f1_score, confusion_matrix
from xgboost import XGBClassifier
from scipy import stats
import cfg, run2
def matrix(key, want=None, topvar=None, raw=False):
    """stream a series, return (beta DataFrame cpg x sample, meta, labels)"""
    c=cfg.C[key]; g=c.get('gse',key)
    m=pd.read_csv(f'meta/{g}.csv',dtype=str)
    y=c['label'](m); m=m[y.notna()].copy(); y=y[y.notna()]
    if c['src']=='matrix':
        ls=subprocess.run(['curl','-sS','-m','60',run2.base(g)+'matrix/'],capture_output=True,text=True).stdout
        files=re.findall(r'href="(GSE[^"]+_series_matrix\.txt\.gz)"',ls)
        paths=[run2.base(g)+'matrix/'+f for f in files]
    else: paths=[run2.base(g)+'suppl/'+c['src']]
    BUF=[];IDS=[];mm=None
    for url in paths:
        sep=run2.sniff_url(url); pr=run2.stream(url)
        rdr=pd.read_csv(pr.stdout,sep=sep,comment='!' if c['src']=='matrix' else None,skiprows=c.get('skip'),
                        usecols=c.get('usecols'),index_col=0,chunksize=40000,low_memory=False,engine='c')
        mp=None
        for ch in rdr:
            if c.get('idx'): ch=ch.set_index(c['idx'])
            if mp is None:
                if c['src']=='matrix': mp={col:i for col in ch.columns for i in m.index if m.at[i,'gsm']==str(col).strip('"')}
                elif c.get('mapfile'):
                    g2=json.load(open(c['mapfile'])); gi={m.at[i,'gsm']:i for i in m.index}
                    mp={col:gi[g2[str(col).strip('"')]] for col in ch.columns if str(col).strip('"') in g2 and g2[str(col).strip('"')] in gi}
                else: mp=run2.colmap(list(ch.columns),m,c.get('colmap'))
                used=[i for i in m.index if i in set(mp.values())]
                inv={v:k for k,v in mp.items()}
                if mm is None: mm=m.loc[used]; yy=y.loc[used]; cols=[inv[i] for i in used]
                else:
                    if not set(mm.index).issubset(set(used)): break
                    cols=[inv[i] for i in mm.index]
            ch.index=ch.index.astype(str).str.strip('"').str.replace(r'_[A-Z]{2}\d+$','',regex=True)
            ch=ch[~ch.index.duplicated()]; ch=ch[ch.index.str.startswith('cg')]
            if want is not None: ch=ch[ch.index.isin(want)]
            if not len(ch): continue
            V=ch[cols].apply(pd.to_numeric,errors='coerce').values.astype('float32')
            BUF.append(V); IDS.append(np.asarray(ch.index))
        # Boruyu kapatmadan beklemek kilitlenme uretiyordu: chunk dongusunden
        # erken cikildiginda (ornegin cok platformlu bir seride ikinci dosyanin
        # ornekleri eslesmediginde) 'gzip -dc' yazacak yuz megabaytlarla
        # kaliyor, boru doluyor ve pr.wait() hic donmuyor. GSE89181 bu yuzden
        # yuklemeyi bitiremiyordu: CPU 13 saniyede kalirken duvar saati
        # dakikalarca buyuyordu. Once stdout kapatilir (gzip SIGPIPE alir),
        # sonra kisa bir sure beklenip gerekirse sonlandirilir.
        try:
            pr.stdout.close()
        except Exception:
            pass
        try:
            pr.wait(timeout=20)
        except Exception:
            pr.kill(); pr.wait()
    n=sum(b.shape[0] for b in BUF); ncol=BUF[0].shape[1]
    V=np.empty((n,ncol),dtype='float32'); o=0
    while BUF:
        b=BUF.pop(0); V[o:o+b.shape[0]]=b; o+=b.shape[0]; del b
    ids=np.concatenate(IDS); IDS.clear()
    ismv=np.nanmax(V)>1.5 or np.nanmin(V)<-0.5
    if ismv:
        for a in range(0,len(V),50000): V[a:a+50000]=(1/(1+2**(-V[a:a+50000]))).astype('float32')
    rm=np.nanmean(V,1); ii=np.where(np.isnan(V)); V[ii]=rm[ii[0]].astype('float32')
    if topvar and len(V)>topvar:
        keep=np.argsort(-V.var(1))[:topvar]; V=V[keep]; ids=ids[keep]
    keep=~pd.Index(ids).duplicated()
    if not keep.all(): V=V[keep]; ids=ids[keep]
    if raw: return V, ids, mm, np.asarray(yy,float)
    df=pd.DataFrame(V,index=ids,columns=list(mm.gsm)); del V
    return df, mm, np.asarray(yy,float)
def models():
    return {'XGBoost':lambda:XGBClassifier(n_estimators=300,max_depth=3,learning_rate=0.1,subsample=0.8,colsample_bytree=0.5,eval_metric='logloss',n_jobs=2,verbosity=0),
            'Random Forest':lambda:RandomForestClassifier(n_estimators=500,n_jobs=2,random_state=0),
            'ElasticNet':lambda:make_pipeline(StandardScaler(),LogisticRegression(penalty='elasticnet',solver='saga',l1_ratio=0.5,C=0.1,max_iter=4000)),
            'SVM (RBF)':lambda:make_pipeline(StandardScaler(),SVC(probability=True,random_state=0)),
            'Logistic Regression':lambda:make_pipeline(StandardScaler(),LogisticRegression(max_iter=4000))}
def select(X,y,K=1000):
    a=X[y==1]; b=X[y==0]
    t,_=stats.ttest_ind(a,b,equal_var=False,nan_policy='omit')
    return np.argsort(-np.abs(np.nan_to_num(t)))[:K]
