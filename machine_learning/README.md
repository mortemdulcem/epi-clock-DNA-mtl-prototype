# Machine learning

Supervised classification of tobacco exposure, the material behind Tables 5 to 8
of the article and the SHAP values of Section 5.4.

## Scripts

| script | what it produces |
| --- | --- |
| `ml_ext.py` | internal cross-validation in GSE117859 and application of the fitted models to three cohorts that took no part in training → `ml_external.json` (Table 5) |
| `ml_fold25.py` | the same internal cross-validation with every fold recorded → `ml_fold25.json` (Tables 6 to 8) |
| `shap_run.py` | SHAP values for the XGBoost classifier → `shap_top15.csv` |

Five algorithms are compared: XGBoost, Random Forest, ElasticNet, an RBF support
vector machine and logistic regression. Feature selection — the 1,000 CpG sites
with the largest Welch t statistic — is repeated inside the training portion of
every fold, so no information from a held-out fold enters either the selection or
the fitting. External cohorts are scored with the fitted model and its selected
sites, without refitting.

## Tables

| file | content |
| --- | --- |
| `fold_level_summary.csv` | mean and standard deviation of each measure across the 25 folds, all five models (Table 6) |
| `confusion_matrices.csv` | TP, FN, FP, TN at a probability threshold of 0.5, every model in every cohort (Table 7) |
| `perfold_xgboost_GSE117859.csv` | the 25 individual folds of the best-performing model (Table 8) |
| `ml_external.json` | pooled internal and external performance (Table 5) |
| `shap_top15.csv` | the fifteen sites with the largest mean absolute SHAP value |

## What the fold-level values show

The pooled out-of-fold estimate and the average of the per-fold estimates are not
the same operation, and they rank the two tree ensembles differently: XGBoost
leads on the pooled AUC (0.838 against 0.835), Random Forest on the fold-level
mean (0.835 against 0.828). The two are separated by less than one standard
deviation on every measure and should be read as indistinguishable in this
cohort. The gap that does survive the fold-to-fold variation is the one between
them and logistic regression.

Specificity varies more between folds than any other measure — 0.073 for
XGBoost, against 0.032 for accuracy — and the confusion matrices show why: in
every cohort and for every algorithm the errors are predominantly false
positives, following the class ratio of the training cohort. A threshold chosen
for the decision at hand, rather than left at 0.5, is a prerequisite for any
applied use.
