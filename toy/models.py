"""Leakage-safe train/validation/test splitting and non-neural classifiers."""
from __future__ import annotations
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def split_indices(y: np.ndarray, seed: int) -> dict[str, np.ndarray]:
    all_idx=np.arange(len(y))
    train, remain=train_test_split(all_idx,test_size=0.40,random_state=seed,stratify=y)
    val,test=train_test_split(remain,test_size=0.50,random_state=seed+1,stratify=y[remain])
    return {"train":np.sort(train),"validation":np.sort(val),"test":np.sort(test)}


class HistogramLikelihood:
    """Naive product of one-dimensional, train-fitted histogram likelihoods."""
    def __init__(self,bins=12): self.bins=bins
    def fit(self,X,y):
        self.edges=[]; self.logratio=[]
        for j in range(X.shape[1]):
            edge=np.unique(np.quantile(X[:,j],np.linspace(0,1,self.bins+1)))
            if len(edge)<3: edge=np.array([-np.inf,np.inf])
            else: edge[0],edge[-1]=-np.inf,np.inf
            h0=np.histogram(X[y==0,j],edge)[0]+1.0; h1=np.histogram(X[y==1,j],edge)[0]+1.0
            self.edges.append(edge); self.logratio.append(np.log(h1/h1.sum())-np.log(h0/h0.sum()))
        return self
    def predict_proba(self,X):
        logodds=np.zeros(len(X))
        for j,(edge,lr) in enumerate(zip(self.edges,self.logratio)):
            b=np.clip(np.searchsorted(edge,X[:,j],side="right")-1,0,len(lr)-1); logodds+=lr[b]
        p=1/(1+np.exp(-np.clip(logodds,-50,50)))
        return np.column_stack((1-p,p))


def fit_models(X,y,splits,names,seed,quick=False):
    tr,va=splits["train"],splits["validation"]
    name_to_i={n:i for i,n in enumerate(names)}
    cut_i=name_to_i["target_pair_chi2"]
    cut_score=-X[:,cut_i]
    candidates=np.quantile(cut_score[tr],np.linspace(.02,.98,97))
    cut_threshold=max(candidates,key=lambda t:accuracy_score(y[va],cut_score[va]>=t))
    logreg=Pipeline([("scale",StandardScaler()),("model",LogisticRegression(max_iter=1500,random_state=seed))])
    logreg.fit(X[tr],y[tr])
    depths=(8,14) if quick else (8,14,None); best=None; best_auc=-1
    for depth in depths:
        rf=RandomForestClassifier(n_estimators=120 if quick else 250,max_depth=depth,min_samples_leaf=3,
                                  n_jobs=-1,random_state=seed,class_weight="balanced")
        rf.fit(X[tr],y[tr]); auc=roc_auc_score(y[va],rf.predict_proba(X[va])[:,1])
        if auc>best_auc: best,best_auc=rf,auc
    hist_idx=[name_to_i[n] for n in ("equal_pair_mass_difference","target_pair_chi2","sphericity")]
    hist=HistogramLikelihood(12).fit(X[tr][:,hist_idx],y[tr])
    return {"physical_cut":(cut_i,cut_threshold),"logistic_regression":logreg,
            "random_forest":best,"histogram_likelihood":(hist,hist_idx),
            "selection":{"rf_validation_auc":best_auc,"rf_max_depth":best.max_depth}}


def model_scores(models,X):
    return {"physical_cut":-X[:,models["physical_cut"][0]],
            "logistic_regression":models["logistic_regression"].predict_proba(X)[:,1],
            "random_forest":models["random_forest"].predict_proba(X)[:,1],
            "histogram_likelihood":models["histogram_likelihood"][0].predict_proba(X[:,models["histogram_likelihood"][1]])[:,1]}
