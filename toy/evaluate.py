"""Metrics, figures, calibration, ablation, and pairing evaluation."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score,confusion_matrix,precision_score,recall_score,
                             roc_auc_score,roc_curve)
from sklearn.calibration import calibration_curve
from features import feature_groups,pairing_choices,truth_pairing_index
from models import model_scores


def _threshold(score,y,val_idx,default=.5):
    thresholds=np.unique(np.quantile(score[val_idx],np.linspace(.01,.99,99)))
    return max(thresholds,key=lambda t:accuracy_score(y[val_idx],score[val_idx]>=t)) if len(thresholds) else default


def evaluate_models(models,X,y,splits,outdir):
    outdir=Path(outdir); figdir=outdir/"figures"; tabdir=outdir/"tables"; figdir.mkdir(parents=True,exist_ok=True); tabdir.mkdir(parents=True,exist_ok=True)
    scores=model_scores(models,X); te=splits["test"]; va=splits["validation"]
    rows=[]; plt.figure(figsize=(6,5))
    for name,score in scores.items():
        threshold=models["physical_cut"][1] if name=="physical_cut" else _threshold(score,y,va)
        pred=score[te]>=threshold; fpr,tpr,_=roc_curve(y[te],score[te]); auc=roc_auc_score(y[te],score[te]); cm=confusion_matrix(y[te],pred)
        rows.append({"model":name,"test_auc":auc,"accuracy":accuracy_score(y[te],pred),"precision":precision_score(y[te],pred,zero_division=0),"recall":recall_score(y[te],pred,zero_division=0),"threshold":threshold,"tn":int(cm[0,0]),"fp":int(cm[0,1]),"fn":int(cm[1,0]),"tp":int(cm[1,1])})
        plt.plot(fpr,tpr,label=f"{name} ({auc:.3f})")
    plt.plot([0,1],[0,1],"k--"); plt.xlabel("False-positive rate"); plt.ylabel("True-positive rate"); plt.legend(fontsize=8); plt.tight_layout(); plt.savefig(figdir/"roc_curve.png",dpi=160); plt.close()
    best=max(rows,key=lambda r:r["test_auc"])["model"]
    score=scores[best]
    plt.figure(figsize=(6,4)); plt.hist(score[te][y[te]==0],bins=35,density=True,alpha=.55,label="direct A"); plt.hist(score[te][y[te]==1],bins=35,density=True,alpha=.55,label="sequential B"); plt.xlabel("classification score"); plt.legend(); plt.tight_layout(); plt.savefig(figdir/"score_distribution.png",dpi=160); plt.close()
    prob_true,prob_pred=calibration_curve(y[te],score[te],n_bins=10,strategy="quantile")
    plt.figure(figsize=(5,5)); plt.plot(prob_pred,prob_true,"o-"); plt.plot([0,1],[0,1],"k--"); plt.xlabel("Mean predicted score"); plt.ylabel("Observed B fraction"); plt.tight_layout(); plt.savefig(figdir/"calibration_curve.png",dpi=160); plt.close()
    pd.DataFrame(rows).to_csv(tabdir/"model_metrics.csv",index=False)
    return rows,scores


def pairing_metrics(p4,observed,groups,assumed_m_y):
    full=observed.all(1); truth=truth_pairing_index(groups); choices=pairing_choices(p4,assumed_m_y)
    denom=max(int(full.sum()),1)
    return {"fully_observed_events":int(full.sum()),"truth_pairing_defined":int(np.sum(truth[full]>=0)),
            "min_mass_difference_accuracy":float(np.sum(choices["min_difference"][full]==truth[full])/denom),
            "min_assumed_mY_accuracy":float(np.sum(choices["min_target"][full]==truth[full])/denom)}


def run_ablation(X,y,names,splits,seed,outdir,quick=False):
    rows=[]; tr,te=splits["train"],splits["test"]
    for group,idx in feature_groups(names).items():
        rf=RandomForestClassifier(n_estimators=80 if quick else 180,max_depth=14,min_samples_leaf=3,n_jobs=-1,random_state=seed)
        rf.fit(X[tr][:,idx],y[tr]); score=rf.predict_proba(X[te][:,idx])[:,1]
        rows.append({"feature_group":group,"n_features":len(idx),"test_auc":roc_auc_score(y[te],score)})
    pd.DataFrame(rows).to_csv(Path(outdir)/"tables"/"ablation.csv",index=False)
    return rows


def save_permutation_importance(model,X,y,names,splits,outdir,seed,quick=False):
    va=splits["validation"]; r=permutation_importance(model,X[va],y[va],scoring="roc_auc",n_repeats=2 if quick else 5,random_state=seed,n_jobs=-1)
    order=np.argsort(r.importances_mean)[::-1][:20]
    pd.DataFrame({"feature":[names[i] for i in order],"auc_drop_mean":r.importances_mean[order],"auc_drop_std":r.importances_std[order]}).to_csv(Path(outdir)/"tables"/"permutation_importance.csv",index=False)
