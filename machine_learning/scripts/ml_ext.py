import numpy as np,pandas as pd,json,sys
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score,accuracy_score,recall_score,f1_score,confusion_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
import ml2
TRAIN='GSE117859'; TESTS=['GSE117860','GSE50660','GSE53045']
KNOWN=['cg05575921','cg21566642','cg06126421','cg03636183','cg19859270','cg09935388','cg25648203','cg23576855','cg12803068','cg14817490']
K=1000
print('loading train',flush=True)
Xtr,mtr,ytr=ml2.matrix(TRAIN,topvar=50000)
A=np.ascontiguousarray(Xtr.values.T.astype('float32')); ids=np.asarray(Xtr.index)
print('train',A.shape,'pos',int(ytr.sum()),flush=True)
MD=ml2.models()
res={'train':TRAIN,'n_train':[int(ytr.sum()),int((1-ytr).sum())],'internal':{},'external':{},'known_baseline':{}}
# internal repeated CV
oof={k:np.zeros((5,len(ytr))) for k in MD}
for rep in range(5):
    for tr,te in StratifiedKFold(5,shuffle=True,random_state=rep).split(A,ytr):
        sel=ml2.select(A[tr],ytr[tr],K)
        for k,mk in MD.items():
            m=mk(); m.fit(A[tr][:,sel],ytr[tr]); oof[k][rep,te]=m.predict_proba(A[te][:,sel])[:,1]
    print('rep',rep,'done',flush=True)
for k in MD:
    pm=oof[k].mean(0); res['internal'][k]=dict(auc=float(roc_auc_score(ytr,pm)),
        acc=float(accuracy_score(ytr,pm>=.5)),sens=float(recall_score(ytr,pm>=.5)),
        spec=float(recall_score(1-ytr,1-(pm>=.5))),f1=float(f1_score(ytr,pm>=.5)))
    print('internal',k,round(res['internal'][k]['auc'],3),flush=True)
# final models on all training data
sel=ml2.select(A,ytr,K); feats=ids[sel]
FIT={k:MD[k]().fit(A[:,sel],ytr) for k in MD}
kn=[c for c in KNOWN if c in set(ids)]
KB=make_pipeline(StandardScaler(),LogisticRegression(max_iter=4000)).fit(Xtr.loc[kn].values.T,ytr)
res['known_cpgs_used']=kn
res['internal_known']=float(roc_auc_score(ytr,KB.predict_proba(Xtr.loc[kn].values.T)[:,1]))
want=set(feats)|set(kn); mu=pd.Series(A[:,sel].mean(0),index=feats); muk=Xtr.loc[kn].mean(axis=1)
np.save('ml_feats.npy',feats)
del Xtr,A
for t in TESTS:
    print('loading',t,flush=True)
    Xt,mt,yt=ml2.matrix(t,want=want)
    B=Xt.reindex(feats).T; B=B.fillna(mu)
    res['external'][t]={'n':[int(yt.sum()),int((1-yt).sum())],'models':{}}
    for k,m in FIT.items():
        p=m.predict_proba(B.values)[:,1]
        res['external'][t]['models'][k]=dict(auc=float(roc_auc_score(yt,p)),
            sens=float(recall_score(yt,p>=.5)),spec=float(recall_score(1-yt,1-(p>=.5))))
        print(' ext',t,k,round(res['external'][t]['models'][k]['auc'],3),flush=True)
    Bk=Xt.reindex(kn).T.fillna(muk)
    res['known_baseline'][t]=float(roc_auc_score(yt,KB.predict_proba(Bk.values)[:,1]))
    print(' ext',t,'known-CpG baseline',round(res['known_baseline'][t],3),flush=True)
    del Xt,B
json.dump(res,open('ml_external.json','w'),indent=1); print('DONE')
