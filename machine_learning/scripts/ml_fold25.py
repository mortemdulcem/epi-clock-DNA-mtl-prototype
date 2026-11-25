import numpy as np, json
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, accuracy_score, recall_score, f1_score, confusion_matrix
import ml2
TRAIN='GSE117859'; K=1000
print('loading',TRAIN,flush=True)
Xtr,mtr,ytr=ml2.matrix(TRAIN,topvar=50000)
A=np.ascontiguousarray(Xtr.values.T.astype('float32')); del Xtr
ytr=np.asarray(ytr).astype(int)
print('train',A.shape,'pos',int(ytr.sum()),'neg',int((1-ytr).sum()),flush=True)
MD=ml2.models()
fold={k:[] for k in MD}
oof={k:np.zeros((5,len(ytr))) for k in MD}
for rep in range(5):
    for fi,(tr,te) in enumerate(StratifiedKFold(5,shuffle=True,random_state=rep).split(A,ytr)):
        sel=ml2.select(A[tr],ytr[tr],K)
        for k,mk in MD.items():
            m=mk(); m.fit(A[tr][:,sel],ytr[tr])
            p=m.predict_proba(A[te][:,sel])[:,1]
            oof[k][rep,te]=p
            yh=(p>=.5).astype(int)
            fold[k].append(dict(rep=rep+1,fold=fi+1,n_test=int(len(te)),
                auc=float(roc_auc_score(ytr[te],p)),acc=float(accuracy_score(ytr[te],yh)),
                sens=float(recall_score(ytr[te],yh)),spec=float(recall_score(1-ytr[te],1-yh)),
                f1=float(f1_score(ytr[te],yh))))
        print(' rep',rep+1,'fold',fi+1,'done',flush=True)
out={'train':TRAIN,'n_train':[int(ytr.sum()),int((1-ytr).sum())],'k_cpg':K,'fold':fold,
     'fold_summary':{},'pooled':{},'pooled_cm':{}}
for k in MD:
    for mt in ['auc','acc','sens','spec','f1']:
        v=np.array([f[mt] for f in fold[k]])
        out['fold_summary'].setdefault(k,{})[mt]=[float(v.mean()),float(v.std(ddof=1))]
    pm=oof[k].mean(0); yh=(pm>=.5).astype(int)
    out['pooled'][k]=dict(auc=float(roc_auc_score(ytr,pm)),acc=float(accuracy_score(ytr,yh)),
        sens=float(recall_score(ytr,yh)),spec=float(recall_score(1-ytr,1-yh)),f1=float(f1_score(ytr,yh)))
    out['pooled_cm'][k]=confusion_matrix(ytr,yh).tolist()
json.dump(out,open('ml_fold25.json','w'),indent=1)
print('--- pooled vs published ---')
pub=json.load(open('ml_external.json'))['internal']
for k in MD:
    print(f"{k}: new AUC {out['pooled'][k]['auc']:.4f} | published {pub[k]['auc']:.4f} | diff {abs(out['pooled'][k]['auc']-pub[k]['auc']):.2e}")
print('DONE')
