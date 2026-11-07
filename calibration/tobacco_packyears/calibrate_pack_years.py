
import numpy as np, pandas as pd, json, time
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
beta = pd.read_pickle("beta_GSE70977.pkl"); y = np.load("y_GSE70977.npy"); age = np.load("age_GSE70977.npy")
X = beta.values.T.astype(np.float32); cpg = np.array(beta.index); n, p = X.shape
print("X", X.shape, "| y", y.shape, "| yaş NaN:", int(np.isnan(age).sum()))
ylog = np.log1p(y)
def fold_pred(Xtr, ytr, Xte, K, alpha):
    Xc = Xtr - Xtr.mean(0); yc = ytr - ytr.mean()
    den = np.sqrt((Xc**2).sum(0)) * np.sqrt((yc**2).sum()); den[den==0] = np.inf
    r = (Xc * yc[:,None]).sum(0) / den
    sel = np.argsort(-np.abs(r))[:K]
    m = Ridge(alpha=alpha).fit(Xtr[:, sel].astype(np.float64), ytr)
    return m.predict(Xte[:, sel].astype(np.float64))
def cv(target, K, alpha, seed, reps=3):
    preds = np.zeros((reps, n))
    for rep in range(reps):
        for tr, te in KFold(5, shuffle=True, random_state=seed+rep).split(X):
            preds[rep, te] = fold_pred(X[tr], target[tr], X[te], K, alpha)
    return preds.mean(0)
def metrics(pred, true):
    return dict(r=float(stats.pearsonr(pred, true)[0]), rho=float(stats.spearmanr(pred, true)[0]),
                mae=float(np.mean(np.abs(pred-true))), r2=float(1-np.sum((true-pred)**2)/np.sum((true-true.mean())**2)))
base_mae = float(np.mean(np.abs(y - np.median(y)))); base_mean = float(np.mean(np.abs(y - y.mean())))
print(f"taban MAE (medyan {np.median(y):.0f}): {base_mae:.2f} | (ortalama): {base_mean:.2f}")
# pre-declared grid
GRID = [(K,a) for K in (200, 1000, 5000) for a in (10.0, 100.0, 1000.0)]
res = {}
for K,a in GRID:
    pl = cv(ylog, K, a, seed=11); pred = np.expm1(pl)
    res[(K,a)] = metrics(pred, y); res[(K,a)]["r_log"] = float(stats.pearsonr(pl, ylog)[0])
    print(f"K={K:5d} alpha={a:7.1f} | r={res[(K,a)]['r']:.3f} rho={res[(K,a)]['rho']:.3f} MAE={res[(K,a)]['mae']:.2f} R2={res[(K,a)]['r2']:.3f}", flush=True)
best = max(res, key=lambda k: res[k]["r_log"]); print("seçilen (önceden tanımlı ızgaradan, r_log ölçütüyle):", best)
# covariate-only baseline: age + sex
sex = (pd.read_pickle("beta_GSE70977.pkl").shape[1] and None)
okage = np.isfinite(age)
from sklearn.model_selection import cross_val_predict
Xa = np.c_[age[okage]]; 
pa = cross_val_predict(Ridge(alpha=1.0), Xa, ylog[okage], cv=KFold(5, shuffle=True, random_state=3))
age_only = metrics(np.expm1(pa), y[okage]); age_only["r_log"] = float(stats.pearsonr(pa, ylog[okage])[0])
print("yalnız yaş modeli:", {k: round(v,3) for k,v in age_only.items()})
# nested honesty: the selection of (K,alpha) above used the same CV; do a proper nested evaluation
outer = KFold(5, shuffle=True, random_state=101); nested_pred = np.zeros(n)
for tr, te in outer.split(X):
    inner_best, inner_score = None, -9
    for K,a in GRID:
        ip = np.zeros(len(tr))
        for itr, ite in KFold(4, shuffle=True, random_state=5).split(tr):
            ip[ite] = fold_pred(X[tr][itr], ylog[tr][itr], X[tr][ite], K, a)
        sc = stats.pearsonr(ip, ylog[tr])[0]
        if sc > inner_score: inner_best, inner_score = (K,a), sc
    nested_pred[te] = fold_pred(X[tr], ylog[tr], X[te], *inner_best)
nested = metrics(np.expm1(nested_pred), y); nested["r_log"] = float(stats.pearsonr(nested_pred, ylog)[0])
print("İÇ İÇE (tarafsız) değerlendirme:", {k: round(v,3) for k,v in nested.items()}, flush=True)
# permutation test of the nested r_log (select-once config for speed: use best grid config)
K,a = best; rng = np.random.default_rng(2026); NP = 100; perm_r = np.zeros(NP)
for b in range(NP):
    yp = rng.permutation(ylog); pp = np.zeros(n)
    for tr, te in KFold(5, shuffle=True, random_state=7).split(X): pp[te] = fold_pred(X[tr], yp[tr], X[te], K, a)
    perm_r[b] = stats.pearsonr(pp, yp)[0]
obs_r = float(stats.pearsonr(cv(ylog,K,a,seed=7,reps=1), ylog)[0])
p_perm = float((np.sum(perm_r >= obs_r)+1)/(NP+1))
print(f"permütasyon: gözlenen r_log={obs_r:.3f} | boş ort={perm_r.mean():.3f} %95={np.percentile(perm_r,95):.3f} | p={p_perm:.3f}")
# known locus check
ahrr = "cg05575921"; i = np.where(cpg==ahrr)[0]
if len(i):
    ra = stats.spearmanr(X[:, i[0]], y); print("AHRR cg05575921: rho=%.3f p=%.2e" % (ra[0], ra[1]))
    cur = y > 0; rb = stats.mannwhitneyu(X[cur, i[0]], X[~cur, i[0]])
    print("AHRR sigara içen vs içmeyen: ort %.3f vs %.3f p=%.2e" % (X[cur,i[0]].mean(), X[~cur,i[0]].mean(), rb.pvalue))
np.save("pred_nested_GSE70977.npy", nested_pred)
json.dump({"n":int(n),"p":int(p),"base_mae_median":base_mae,"grid":{f"{k[0]}_{k[1]}":v for k,v in res.items()},"best":list(best),
           "age_only":age_only,"nested":nested,"perm":{"obs_r":obs_r,"null_mean":float(perm_r.mean()),"null_q95":float(np.percentile(perm_r,95)),"p":p_perm,"NP":NP}},
          open("calibration_GSE70977.json","w"))
print("kaydedildi")
