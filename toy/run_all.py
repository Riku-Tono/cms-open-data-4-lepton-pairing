"""One-command baseline study, diagnostics, scans, and ablations."""
from __future__ import annotations
import argparse,json,time,os
from pathlib import Path
_HERE=Path(__file__).resolve().parent
os.environ.setdefault("MPLBACKEND","Agg")
os.environ.setdefault("MPLCONFIGDIR",str(_HERE/".mplconfig"))
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from config import RunConfig,quick_config
from detector import apply_detector
from evaluate import evaluate_models,pairing_metrics,run_ablation,save_permutation_importance
from features import build_features,pair_masses,pairing_choices,truth_pairing_index
from generate import diagnostics,generate_direct,generate_sequential,permute_particles
from kinematics import invariant_mass
from models import fit_models,model_scores,split_indices
from scan import run_scans


ROOT=_HERE; OUT=ROOT/"outputs"


def simulate(cfg):
    rng=np.random.default_rng(cfg.seed); n=cfg.events_per_hypothesis
    raw_a=generate_direct(n,cfg.physics,rng); raw_b=generate_sequential(n,cfg.physics,rng)
    diag={"direct":diagnostics(raw_a),"sequential":diagnostics(raw_b)}
    a=permute_particles(raw_a,rng); b=permute_particles(raw_b,rng)
    pa,ma=apply_detector(a["p4"],cfg.detector,rng); pb,mb=apply_detector(b["p4"],cfg.detector,rng)
    p4=np.concatenate((pa,pb)); mask=np.concatenate((ma,mb)); y=np.r_[np.zeros(n,dtype=int),np.ones(n,dtype=int)]
    X,names=build_features(p4,mask,cfg.physics.m_y)
    return X,names,y,p4,mask,a,b,diag


def sanity_checks(cfg,X,names,y,p4,mask,splits,models):
    rng=np.random.default_rng(cfg.seed+77); tr,te=splits["train"],splits["test"]
    shuffled_aucs=[]
    for rep in range(5):
        shuffled=y.copy(); rng.shuffle(shuffled)
        rf=RandomForestClassifier(n_estimators=50,max_depth=10,min_samples_leaf=4,n_jobs=-1,random_state=cfg.seed+77+rep).fit(X[tr],shuffled[tr])
        shuffled_aucs.append(float(roc_auc_score(shuffled[te],rf.predict_proba(X[te])[:,1])))
    # Same-generator null: fixed repeated independent direct/direct comparisons.
    identical_aucs=[]; n=min(2000 if cfg.events_per_hypothesis<50_000 else 5000,cfg.events_per_hypothesis)
    for rep in range(5):
        d1=permute_particles(generate_direct(n,cfg.physics,rng),rng); d2=permute_particles(generate_direct(n,cfg.physics,rng),rng)
        q1,m1=apply_detector(d1["p4"],cfg.detector,rng); q2,m2=apply_detector(d2["p4"],cfg.detector,rng)
        X0,_=build_features(np.concatenate((q1,q2)),np.concatenate((m1,m2)),cfg.physics.m_y); y0=np.r_[np.zeros(n,dtype=int),np.ones(n,dtype=int)]; s0=split_indices(y0,cfg.seed+78+rep)
        null=RandomForestClassifier(n_estimators=60,max_depth=10,min_samples_leaf=4,n_jobs=-1,random_state=cfg.seed+78+rep).fit(X0[s0["train"]],y0[s0["train"]])
        identical_aucs.append(float(roc_auc_score(y0[s0["test"]],null.predict_proba(X0[s0["test"]])[:,1])))
    # Re-permute already measured objects; true invariant representation should be stable.
    order=np.argsort(rng.random((len(p4),4)),axis=1); rows=np.arange(len(p4))[:,None]
    Xp,_=build_features(p4[rows,order],mask[rows,order],cfg.physics.m_y)
    base=roc_auc_score(y[te],models["random_forest"].predict_proba(X[te])[:,1]); perm=roc_auc_score(y[te],models["random_forest"].predict_proba(Xp[te])[:,1])
    overlap=len(set(splits["train"]) & set(splits["test"]))
    forbidden=[n for n in names if any(x in n.lower() for x in ("truth","history","hypothesis","label"))]
    return {"label_shuffle_auc_repeats":shuffled_aucs,"label_shuffle_auc_mean":float(np.mean(shuffled_aucs)),"label_shuffle_auc_std":float(np.std(shuffled_aucs)),"identical_generator_auc_repeats":identical_aucs,"identical_generator_auc_mean":float(np.mean(identical_aucs)),"identical_generator_auc_std":float(np.std(identical_aucs)),"particle_reordering_auc":float(perm),"particle_reordering_auc_abs_change":float(abs(base-perm)),"train_test_overlap":overlap,"forbidden_feature_names":forbidden}


def reconstructed_mass_sanity(p4,mask,a,b,m_y):
    n=len(a["p4"]); pa=p4[:n]; pb=p4[n:]; full_b=mask[n:].all(1)
    truth=truth_pairing_index(b["truth_group"]); choices=pairing_choices(pb,m_y); rows=np.arange(n)
    selected=choices["masses"][rows,np.maximum(truth,0)].ravel()
    selected=selected[np.repeat(full_b,2)]
    a_all=pair_masses(pa)[mask[:n].all(1)].ravel()
    edges=np.arange(0,501,2.0); ha=np.histogram(a_all,edges)[0]
    return {"sequential_truth_pair_mean_gev":float(np.mean(selected)),"sequential_truth_pair_std_gev":float(np.std(selected)),"sequential_truth_fraction_within_5pct_mY":float(np.mean(np.abs(selected-m_y)<.05*m_y)),"direct_max_fraction_in_any_2gev_bin":float(ha.max()/max(ha.sum(),1)),"direct_fully_observed_pairs":int(len(a_all))}


def mass_plot(p4,y,out):
    pm=pair_masses(p4); plt.figure(figsize=(7,4)); plt.hist(pm[y==0].ravel(),bins=70,density=True,histtype="step",label="A: all pairs"); plt.hist(pm[y==1].ravel(),bins=70,density=True,histtype="step",label="B: all pairs"); plt.xlabel("pair invariant mass [GeV]"); plt.legend(); plt.tight_layout(); plt.savefig(out/"figures"/"pair_mass_distribution.png",dpi=160); plt.close()


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--quick",action="store_true"); ap.add_argument("--seed",type=int,default=20260802); ap.add_argument("--skip-scan",action="store_true"); args=ap.parse_args()
    cfg=quick_config(args.seed) if args.quick else RunConfig(seed=args.seed)
    for d in (OUT/"figures",OUT/"tables",OUT/"logs"): d.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter(); print(f"[1/6] generating {cfg.events_per_hypothesis} events per hypothesis",flush=True); X,names,y,p4,mask,a,b,diag=simulate(cfg); generation_seconds=time.perf_counter()-start
    print("[2/6] fitting and evaluating classifiers",flush=True)
    splits=split_indices(y,cfg.seed); models=fit_models(X,y,splits,names,cfg.seed,args.quick)
    metrics,scores=evaluate_models(models,X,y,splits,OUT)
    pairing=pairing_metrics(p4[len(a["p4"]):],mask[len(a["p4"]):],b["truth_group"],cfg.physics.m_y); print("[3/6] running ablations and permutation importance",flush=True)
    ablation=run_ablation(X,y,names,splits,cfg.seed,OUT,args.quick); save_permutation_importance(models["random_forest"],X,y,names,splits,OUT,cfg.seed,args.quick)
    print("[4/6] running null and leakage diagnostics",flush=True); sanity=sanity_checks(cfg,X,names,y,p4,mask,splits,models); mass_sanity=reconstructed_mass_sanity(p4,mask,a,b,cfg.physics.m_y); mass_plot(p4,y,OUT)
    print("[5/6] running parameter scans",flush=True)
    scans,heat=([],[]) if args.skip_scan else run_scans(cfg,OUT,args.quick)
    report={"mode":"quick" if args.quick else "full","seed":cfg.seed,"events_per_hypothesis":cfg.events_per_hypothesis,"n_features":len(names),"generation_and_features_seconds":generation_seconds,"total_seconds":time.perf_counter()-start,"generator_diagnostics":diag,"reconstructed_mass_sanity":mass_sanity,"model_selection":models["selection"],"metrics":metrics,"pairing":pairing,"ablation":ablation,"sanity_checks":sanity,"heatmap_auc":heat}
    (OUT/"logs"/"run_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8"); print("[6/6] saved report and figures",flush=True)
    print(json.dumps(report,indent=2))


if __name__=="__main__": main()
