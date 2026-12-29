"""One-at-a-time scans and mY/mX versus resolution heatmap."""
from __future__ import annotations
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from config import MASS_RATIOS,MISSING_RATES,RESOLUTION_A,WIDTH_RATIOS,RunConfig
from detector import apply_detector
from features import build_features
from generate import generate_direct,generate_sequential,permute_particles
from models import split_indices


def condition_auc(cfg:RunConfig,n:int,seed:int)->float:
    rng=np.random.default_rng(seed); a=permute_particles(generate_direct(n,cfg.physics,rng),rng); b=permute_particles(generate_sequential(n,cfg.physics,rng),rng)
    pa,ma=apply_detector(a["p4"],cfg.detector,rng); pb,mb=apply_detector(b["p4"],cfg.detector,rng)
    X,names=build_features(np.concatenate((pa,pb)),np.concatenate((ma,mb)),cfg.physics.m_y); y=np.r_[np.zeros(n,dtype=int),np.ones(n,dtype=int)]
    sp=split_indices(y,seed); tr,te=sp["train"],sp["test"]
    rf=RandomForestClassifier(n_estimators=70,max_depth=14,min_samples_leaf=3,n_jobs=-1,random_state=seed)
    rf.fit(X[tr],y[tr]); return float(roc_auc_score(y[te],rf.predict_proba(X[te])[:,1]))


def run_scans(cfg:RunConfig,outdir,quick=False):
    if quick: masses=(.10,.30,.48); resolutions=(0,.10,.30); missing=(0,.10,.20); widths=(0,.10,.20); n=500
    else: masses=MASS_RATIOS; resolutions=RESOLUTION_A; missing=MISSING_RATES; widths=WIDTH_RATIOS; n=3000
    rows=[]; counter=0
    def record(scan,value,c):
        nonlocal counter; auc=condition_auc(c,n,cfg.seed+1000+counter); counter+=1; rows.append({"scan":scan,"value":value,"test_auc":auc}); return auc
    for x in masses: record("mY_over_mX",x,replace(cfg,physics=replace(cfg.physics,m_y=x*cfg.physics.m_x)))
    for x in resolutions: record("resolution_a",x,replace(cfg,detector=replace(cfg.detector,resolution_a=x)))
    for x in missing: record("missing_rate",x,replace(cfg,detector=replace(cfg.detector,missing_rate=x)))
    for x in widths: record("gammaY_over_mY",x,replace(cfg,physics=replace(cfg.physics,gamma_y_over_m_y=x)))
    heat=np.zeros((len(resolutions),len(masses)))
    for i,a in enumerate(resolutions):
        for j,m in enumerate(masses):
            c=replace(cfg,physics=replace(cfg.physics,m_y=m*cfg.physics.m_x),detector=replace(cfg.detector,resolution_a=a)); heat[i,j]=condition_auc(c,n,cfg.seed+5000+counter); counter+=1
    outdir=Path(outdir); pd.DataFrame(rows).to_csv(outdir/"tables"/"one_variable_scans.csv",index=False); pd.DataFrame(heat,index=resolutions,columns=masses).to_csv(outdir/"tables"/"auc_heatmap.csv")
    fig,ax=plt.subplots(figsize=(7,4.5)); im=ax.imshow(heat,origin="lower",aspect="auto",vmin=.5,vmax=1,cmap="viridis",extent=[min(masses),max(masses),min(resolutions),max(resolutions)])
    levels=[level for level in (.55,.60) if float(np.min(heat)) <= level <= float(np.max(heat))]
    if levels: ax.contour(masses,resolutions,heat,levels=levels,colors=["red" if x==.55 else "orange" for x in levels],linewidths=1.5)
    else: ax.text(.02,.02,"No AUC < 0.60 grid point",transform=ax.transAxes,color="white",fontsize=9,bbox={"facecolor":"black","alpha":.55,"pad":3})
    ax.set_xlabel("mY / mX"); ax.set_ylabel("energy resolution a"); fig.colorbar(im,ax=ax,label="test AUC (fixed RF)"); fig.tight_layout(); fig.savefig(outdir/"figures"/"auc_heatmap.png",dpi=180); plt.close(fig)
    return rows,heat.tolist()
