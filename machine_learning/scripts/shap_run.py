import numpy as np,pandas as pd,json,ml2
from xgboost import XGBClassifier
import shap
X,m,y=ml2.matrix('GSE117859',topvar=50000)
A=np.ascontiguousarray(X.values.T.astype('float32')); ids=np.asarray(X.index)
sel=ml2.select(A,y,1000); feats=ids[sel]
mdl=XGBClassifier(n_estimators=300,max_depth=3,learning_rate=0.1,subsample=0.8,colsample_bytree=0.5,eval_metric='logloss',n_jobs=2,verbosity=0).fit(A[:,sel],y)
sv=shap.TreeExplainer(mdl).shap_values(A[:,sel])
imp=np.abs(sv).mean(0)
o=np.argsort(-imp)[:15]
d=pd.DataFrame({'cpg':feats[o],'mean_abs_shap':imp[o],
                'dbeta':[A[y==1,sel[i]].mean()-A[y==0,sel[i]].mean() for i in o]})
d.to_csv('shap_top15.csv',index=False); print(d.to_string(index=False))
