"""Repeated-seed conditional/domain-shift scans and rare-signal metrics."""
from __future__ import annotations
from dataclasses import dataclass,replace
from pathlib import Path
import os
os.environ.setdefault("MPLBACKEND","Agg")
os.environ.setdefault("MPLCONFIGDIR",str(Path(__file__).resolve().parent/".mplconfig"))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score,precision_recall_curve,roc_auc_score
from config import DetectorConfig,PhysicsConfig
from features import build_features,pairing_choices
from generate import permute_particles
from models import split_indices
from stage2_config import FPR_GRID,MASS_GRID,MERGE_GRID,MIXTURE_GRID,WIDTH_GRID,Stage2Config
from stage2_physics import apply_detector_with_merging,generate_sequential_relativistic,generate_structured_direct


@dataclass(frozen=True)
class Condition:
    family:str
    mass_ratio:float=.30
    width_ratio:float=0.0
    r_merge:float=0.0
    def key(self): return f"{self.family}|m={self.mass_ratio:g}|w={self.width_ratio:g}|r={self.r_merge:g}"


def condition_grid(quick=False):
    widths=(0.,.2,.6) if quick else WIDTH_GRID; merges=(0.,.2,.4) if quick else MERGE_GRID
    masses=(.05,.30,.48) if quick else MASS_GRID; merge2=(0.,.2,.4) if quick else MERGE_GRID
    out=[Condition("width",width_ratio=x) for x in widths]
    out += [Condition("merge",r_merge=x) for x in merges]
    out += [Condition("mass_merge",mass_ratio=m,r_merge=r) for m in masses for r in merge2]
    return out


def make_dataset(n:int,seed:int,condition:Condition,cfg:Stage2Config,assumed_m_y:float):
    rng=np.random.default_rng(seed); phys=PhysicsConfig(m_y=500.*condition.mass_ratio,gamma_y_over_m_y=condition.width_ratio)
    a=permute_particles(generate_structured_direct(n,phys,rng,cfg.structured_strength,cfg.structured_sigma_over_my),rng)
    b=permute_particles(generate_sequential_relativistic(n,phys,rng),rng)
    det=DetectorConfig(); pa,ma,ca=apply_detector_with_merging(a["p4"],det,rng,condition.r_merge); pb,mb,cb=apply_detector_with_merging(b["p4"],det,rng,condition.r_merge)
    X,names=build_features(np.concatenate((pa,pb)),np.concatenate((ma,mb)),assumed_m_y)
    y=np.r_[np.zeros(n,dtype=np.int8),np.ones(n,dtype=np.int8)]
    diag={"structured_acceptance":a["structured_sampling"]["acceptance"],"structured_retained_efficiency":a["structured_sampling"].get("retained_efficiency",a["structured_sampling"]["acceptance"]),
          "width_acceptance":b["width_sampling"]["acceptance"],"width_retained_efficiency":b["width_sampling"].get("retained_efficiency",b["width_sampling"]["acceptance"]),
          "mean_objects_A":float(ma.sum(1).mean()),"mean_objects_B":float(mb.sum(1).mean()),
          "merged_constituents_A":int(np.sum(ca>1)),"merged_constituents_B":int(np.sum(cb>1))}
    return X,y,names,diag,np.concatenate((pa,pb)),np.concatenate((ma,mb))


def make_class_features(n:int,seed:int,condition:Condition,cfg:Stage2Config,assumed_m_y:float,label:int):
    rng=np.random.default_rng(seed); phys=PhysicsConfig(m_y=500.*condition.mass_ratio,gamma_y_over_m_y=condition.width_ratio)
    sample=(generate_structured_direct(n,phys,rng,cfg.structured_strength,cfg.structured_sigma_over_my)
            if label==0 else generate_sequential_relativistic(n,phys,rng))
    sample=permute_particles(sample,rng); p4,mask,_=apply_detector_with_merging(sample["p4"],DetectorConfig(),rng,condition.r_merge)
    X,names=build_features(p4,mask,assumed_m_y)
    return X,names


def retarget_assumed_mass(X,names,p4,assumed_m_y):
    """Change only the explicitly assumed-mY feature on the same observations."""
    out=X.copy(); choices=pairing_choices(p4,assumed_m_y); rows=np.arange(len(p4)); selected=choices["masses"][rows,choices["min_target"]]
    out[:,names.index("target_pair_chi2")]=np.sum((selected-assumed_m_y)**2,axis=1)
    return out


def new_rf(cfg:Stage2Config,seed:int):
    return RandomForestClassifier(n_estimators=cfg.rf_trees,max_depth=cfg.rf_depth,min_samples_leaf=3,
                                  n_jobs=-1,random_state=seed,class_weight="balanced")


def bootstrap_summary(values,seed,reps):
    v=np.asarray(values,float); rng=np.random.default_rng(seed)
    means=np.mean(rng.choice(v,size=(reps,len(v)),replace=True),axis=1)
    return {"mean_auc":float(v.mean()),"std_seed":float(v.std(ddof=1)) if len(v)>1 else 0.,
            "ci95_low":float(np.quantile(means,.025)),"ci95_high":float(np.quantile(means,.975)),"n_seeds":len(v)}


def run_repeated_scans(cfg:Stage2Config,outdir,quick=False):
    baseline=Condition("baseline"); conditions=condition_grid(quick); rows=[]; diagnostics=[]
    for s in range(cfg.seeds):
        seed=cfg.base_seed+s; X0,y0,names,d0,_,_=make_dataset(cfg.events_per_class,seed,baseline,cfg,150.)
        split0=split_indices(y0,seed); base_model=new_rf(cfg,seed).fit(X0[split0["train"]],y0[split0["train"]])
        for k,c in enumerate(conditions):
            target_seed=(seed*1000+k+1)%(2**32-1)
            # Conditional features may use the known target mY; domain features stay at baseline mY.
            Xc,yc,target_names,diag,target_p4,_=make_dataset(cfg.events_per_class,target_seed,c,cfg,500.*c.mass_ratio)
            sp=split_indices(yc,target_seed); conditional=new_rf(cfg,target_seed).fit(Xc[sp["train"]],yc[sp["train"]])
            auc_c=roc_auc_score(yc[sp["test"]],conditional.predict_proba(Xc[sp["test"]])[:,1])
            Xd=retarget_assumed_mass(Xc,target_names,target_p4,150.) if c.mass_ratio!=.30 else Xc
            auc_d=roc_auc_score(yc,base_model.predict_proba(Xd)[:,1])
            common={"seed":seed,"derived_seed":target_seed,"condition":c.key(),"family":c.family,"mass_ratio":c.mass_ratio,"width_ratio":c.width_ratio,"r_merge":c.r_merge}
            rows += [{**common,"mode":"conditional","auc":auc_c},{**common,"mode":"domain_shift","auc":auc_d}]
            diagnostics.append({**common,**diag})
            print(f"scan seed {s+1}/{cfg.seeds} condition {k+1}/{len(conditions)}",flush=True)
    raw=pd.DataFrame(rows); summaries=[]
    for keys,g in raw.groupby(["condition","family","mass_ratio","width_ratio","r_merge","mode"],sort=False):
        summaries.append({"condition":keys[0],"family":keys[1],"mass_ratio":keys[2],"width_ratio":keys[3],"r_merge":keys[4],"mode":keys[5],
                          **bootstrap_summary(g.auc,cfg.base_seed+len(summaries),cfg.bootstrap_replicates)})
    summary=pd.DataFrame(summaries); out=Path(outdir); raw.to_csv(out/"tables"/"scan_seed_results.csv",index=False); summary.to_csv(out/"tables"/"scan_summary.csv",index=False); pd.DataFrame(diagnostics).to_csv(out/"tables"/"generation_diagnostics.csv",index=False)
    return raw,summary


def _weighted_ap_and_curve(background,signal,f):
    y=np.r_[np.zeros(len(background),dtype=int),np.ones(len(signal),dtype=int)]; score=np.r_[background,signal]
    weights=np.r_[np.full(len(background),(1-f)/len(background)),np.full(len(signal),f/len(signal))]
    ap=average_precision_score(y,score,sample_weight=weights); precision,recall,_=precision_recall_curve(y,score,sample_weight=weights)
    return float(ap),precision,recall


def run_rare_signal(cfg:Stage2Config,outdir,quick=False):
    rows=[]; curve=None; baseline=Condition("baseline")
    for s in range(cfg.seeds):
        seed=cfg.base_seed+500+s; X,y,_,_,_,_=make_dataset(cfg.events_per_class,seed,baseline,cfg,150.); sp=split_indices(y,seed); model=new_rf(cfg,seed).fit(X[sp["train"]],y[sp["train"]])
        Xbg,_=make_class_features(cfg.rare_background_events,seed+10000,baseline,cfg,150.,0)
        Xsig,_=make_class_features(cfg.rare_signal_events,seed+20000,baseline,cfg,150.,1)
        bg=model.predict_proba(Xbg)[:,1]; sig=model.predict_proba(Xsig)[:,1]
        t50=np.quantile(sig,.5); fpr50=max(float(np.mean(bg>=t50)),1/len(bg)); rejection=1/fpr50
        effs={fpr:float(np.mean(sig>=np.quantile(bg,1-fpr))) for fpr in FPR_GRID}
        for f in MIXTURE_GRID:
            ap,precision,recall=_weighted_ap_and_curve(bg,sig,f)
            significances={}
            for fpr,eff in effs.items():
                S=1e6*f*eff; B=1e6*(1-f)*fpr; significances[fpr]=S/np.sqrt(max(B,1e-12))
            rows.append({"seed":seed,"signal_fraction":f,"average_precision":ap,"background_rejection_at_50pct_signal":rejection,
                         "signal_eff_at_fpr_1e-2":effs[1e-2],"signal_eff_at_fpr_1e-3":effs[1e-3],"signal_eff_at_fpr_1e-4":effs[1e-4],
                         "expected_s_over_sqrt_b_fpr_1e-2_N1e6":significances[1e-2],
                         "expected_s_over_sqrt_b_fpr_1e-3_N1e6":significances[1e-3],
                         "expected_s_over_sqrt_b_fpr_1e-4_N1e6":significances[1e-4],
                         "descriptive_max_s_over_sqrt_b_N1e6":max(significances.values()),
                         "background_events":len(bg),"signal_events":len(sig),"empirical_fpr_resolution":1/len(bg)})
            if curve is None and f==1e-3: curve=(recall,precision)
    raw=pd.DataFrame(rows); summary=raw.groupby("signal_fraction").agg(["mean","std"]); out=Path(outdir); raw.to_csv(out/"tables"/"rare_signal_seed_results.csv",index=False); summary.to_csv(out/"tables"/"rare_signal_summary.csv")
    if curve:
        plt.figure(figsize=(5.5,4.5)); plt.plot(curve[0],curve[1]); plt.xlabel("Recall"); plt.ylabel("Precision"); plt.title("Representative PR curve, f=1e-3"); plt.tight_layout(); plt.savefig(out/"figures"/"rare_signal_pr_curve.png",dpi=170); plt.close()
    return raw


def plot_stage2(summary,outdir):
    out=Path(outdir); width=summary[summary["family"]=="width"]
    fig,ax=plt.subplots(figsize=(6,4))
    for mode,g in width.groupby("mode"):
        g=g.sort_values("width_ratio"); ax.errorbar(g["width_ratio"],g["mean_auc"],yerr=g["std_seed"],marker="o",label=mode)
    ax.set(xlabel="GammaY / mY",ylabel="mean test AUC"); ax.legend(); fig.tight_layout(); fig.savefig(out/"figures"/"width_scan_modes.png",dpi=170); plt.close(fig)
    mm=summary[summary["family"]=="mass_merge"]
    for mode in ("conditional","domain_shift"):
        g=mm[mm["mode"]==mode]; pivot=g.pivot(index="r_merge",columns="mass_ratio",values="mean_auc"); std=g.pivot(index="r_merge",columns="mass_ratio",values="std_seed")
        for data,label,cmap in ((pivot,"mean AUC","viridis"),(std,"seed standard deviation","magma")):
            fig,ax=plt.subplots(figsize=(8,4.8)); im=ax.imshow(data.values,origin="lower",aspect="auto",cmap=cmap)
            ax.set_xticks(range(len(data.columns)),[f"{x:g}" for x in data.columns]); ax.set_yticks(range(len(data.index)),[f"{x:g}" for x in data.index])
            for i in range(data.shape[0]):
                for j in range(data.shape[1]): ax.text(j,i,f"{data.iloc[i,j]:.4f}",ha="center",va="center",fontsize=7,color="white" if data.iloc[i,j]<np.nanmedian(data.values) else "black")
            ax.set(xlabel="mY / mX",ylabel="R_merge",title=f"{mode}: {label}"); fig.colorbar(im,ax=ax,label=label); fig.tight_layout(); fig.savefig(out/"figures"/f"mass_merge_{mode}_{'mean' if label=='mean AUC' else 'std'}.png",dpi=180); plt.close(fig)
        loss=np.maximum(1-pivot.values,1e-6); fig,ax=plt.subplots(figsize=(8,4.8)); im=ax.imshow(np.log10(loss),origin="lower",aspect="auto",cmap="cividis"); ax.set_xticks(range(len(pivot.columns)),[f"{x:g}" for x in pivot.columns]); ax.set_yticks(range(len(pivot.index)),[f"{x:g}" for x in pivot.index]); ax.set(xlabel="mY / mX",ylabel="R_merge",title=f"{mode}: log10(1-AUC)"); fig.colorbar(im,ax=ax); fig.tight_layout(); fig.savefig(out/"figures"/f"mass_merge_{mode}_log1mauc.png",dpi=180); plt.close(fig)
