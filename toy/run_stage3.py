"""Stage-3 history-information audit. Writes only under outputs/stage3/."""
from __future__ import annotations
import argparse,json,os,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
os.environ.setdefault("MPLBACKEND","Agg"); os.environ.setdefault("MPLCONFIGDIR",str(HERE/".mplconfig"))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from config import DetectorConfig,PhysicsConfig
from features import build_features
from generate import permute_particles
from models import split_indices
from stage2_physics import apply_detector_with_merging,generate_sequential_relativistic,generate_structured_direct
from stage3_config import DISTANCE_OBSERVABLES,MODELS,WIDTHS,Stage3Config,quick_stage3_config,seed_count
from stage3_metrics import distribution_distances,event_matching_audit
from stage3_physics import generate_sequential_amplitude

OUT=HERE/"outputs"/"stage3"


def bootstrap(values,reps,seed):
    v=np.asarray(values,float); rng=np.random.default_rng(seed); means=rng.choice(v,size=(reps,len(v)),replace=True).mean(1)
    return float(v.mean()),float(v.std(ddof=1)) if len(v)>1 else 0.,float(np.quantile(means,.025)),float(np.quantile(means,.975))


def _primary_observables(audit,X,names):
    lookup={n:X[:,i] for i,n in enumerate(names)}
    return {"best_pair_mass":audit["best_pair_mass"],"pair_mass_difference":audit["pair_mass_difference"],
        "best_second_gap":audit["chi2_best_second_gap"],"matching_entropy":audit["chi2_entropy"],
        "thrust":lookup["thrust"],"sphericity":lookup["sphericity"],"aplanarity":lookup["aplanarity"],
        "minimum_pair_mass":audit["minimum_pair_mass"],"maximum_pair_mass":audit["maximum_pair_mass"]}


def _event_payload(a,b,label,valid,model,width,seed,X,names):
    def join(key,dtype=None):
        x=np.concatenate((a[key],b[key])); return x.astype(dtype) if dtype else x
    payload={"label":label.astype(np.int8),"event_index":np.arange(len(label),dtype=np.int32),"valid_four":valid,
        "matching_masses":join("matching_masses",np.float32),"difference_score":join("difference_score",np.float32),
        "chi2_score":join("chi2_score",np.float32),"difference_order":join("difference_order",np.int8),"chi2_order":join("chi2_order",np.int8),
        "difference_best":join("difference_sorted")[:,0].astype(np.float32),
        "difference_second":join("difference_sorted")[:,1].astype(np.float32),"difference_worst":join("difference_sorted")[:,2].astype(np.float32),
        "chi2_best":join("chi2_sorted")[:,0].astype(np.float32),"chi2_second":join("chi2_sorted")[:,1].astype(np.float32),
        "chi2_worst":join("chi2_sorted")[:,2].astype(np.float32),"difference_best_second_gap":join("difference_best_second_gap",np.float32),
        "chi2_best_second_gap":join("chi2_best_second_gap",np.float32),"difference_probability":join("difference_probability",np.float32),
        "chi2_probability":join("chi2_probability",np.float32),"difference_entropy":join("difference_entropy",np.float32),
        "chi2_entropy":join("chi2_entropy",np.float32),"truth_matching":join("truth_matching",np.int8),
        "truth_rank_difference":join("truth_rank_difference",np.int8),"truth_rank_chi2":join("truth_rank_chi2",np.int8),
        "true_pair_masses":join("true_pair_masses",np.float32),"cross_pair_masses":join("cross_pair_masses",np.float32),
        "true_pair_delta_r":join("true_pair_delta_r",np.float32),"cross_pair_delta_r":join("cross_pair_delta_r",np.float32),
        "best_pair_mass":join("best_pair_mass",np.float32),"pair_mass_difference":join("pair_mass_difference",np.float32),
        "minimum_pair_mass":join("minimum_pair_mass",np.float32),"maximum_pair_mass":join("maximum_pair_mass",np.float32),
        "thrust":X[:,names.index("thrust")].astype(np.float32),"sphericity":X[:,names.index("sphericity")].astype(np.float32),
        "aplanarity":X[:,names.index("aplanarity")].astype(np.float32),"model":np.array(model),"width_ratio":np.array(width),"seed":np.array(seed)}
    return payload


def run_one(model,width,rep,cfg,event_dir):
    model_i=MODELS.index(model); width_i=WIDTHS.index(width); seed=(cfg.base_seed+model_i*1_000_000+width_i*10_000+rep)%(2**32-1)
    rng=np.random.default_rng(seed); phys=PhysicsConfig(m_y=150.,gamma_y_over_m_y=width)
    sa=generate_structured_direct(cfg.events_per_class,phys,rng,8.,.35); sa=permute_particles(sa,rng)
    if model=="fixed_width_toy": sb=generate_sequential_relativistic(cfg.events_per_class,phys,rng); sampling=sb["width_sampling"]
    else: sb=generate_sequential_amplitude(cfg.events_per_class,phys,rng); sampling=sb["amplitude_sampling"]
    sb=permute_particles(sb,rng); det=DetectorConfig()
    pa,ma,_=apply_detector_with_merging(sa["p4"],det,rng,0.); pb,mb,_=apply_detector_with_merging(sb["p4"],det,rng,0.)
    aa=event_matching_audit(pa,ma,150.,None,cfg.mass_sigma_fraction,cfg.difference_temperature,width)
    # A has no truth: use explicit all-minus-one groups only for storage shape.
    for key in ("truth_matching","truth_rank_difference","truth_rank_chi2"): aa[key][:]=-1
    ab=event_matching_audit(pb,mb,150.,sb["truth_group"],cfg.mass_sigma_fraction,cfg.difference_temperature,width)
    p4=np.concatenate((pa,pb)); mask=np.concatenate((ma,mb)); label=np.r_[np.zeros(cfg.events_per_class,dtype=np.int8),np.ones(cfg.events_per_class,dtype=np.int8)]
    X,names=build_features(p4,mask,150.); split=split_indices(label,seed)
    rf=RandomForestClassifier(n_estimators=cfg.rf_trees,max_depth=cfg.rf_depth,min_samples_leaf=3,n_jobs=-1,random_state=seed,class_weight="balanced")
    rf.fit(X[split["train"]],label[split["train"]]); auc=float(roc_auc_score(label[split["test"]],rf.predict_proba(X[split["test"]])[:,1]))
    valid_a=aa["valid_four"]; valid_b=ab["valid_four"]; good_b=valid_b&(ab["truth_matching"]>=0)
    obs_a=_primary_observables(aa,X[:cfg.events_per_class],names); obs_b=_primary_observables(ab,X[cfg.events_per_class:],names)
    dist=[]
    for obs in DISTANCE_OBSERVABLES:
        d=distribution_distances(obs_a[obs][valid_a],obs_b[obs][valid_b])
        for metric,value in d.items(): dist.append({"model":model,"width_ratio":width,"rep":rep,"seed":seed,"observable":obs,"metric":metric,"value":value})
    row={"model":model,"width_ratio":width,"rep":rep,"seed":seed,"conditional_auc":auc,
        "pairing_accuracy_chi2":float(np.mean(ab["truth_rank_chi2"][good_b]==1)),
        "pairing_accuracy_difference":float(np.mean(ab["truth_rank_difference"][good_b]==1)),
        "truth_rank_chi2_mean":float(np.mean(ab["truth_rank_chi2"][good_b])),
        "truth_rank_difference_mean":float(np.mean(ab["truth_rank_difference"][good_b])),
        "matching_entropy_B":float(np.mean(ab["chi2_entropy"][valid_b])),"matching_entropy_A":float(np.mean(aa["chi2_entropy"][valid_a])),
        "difference_entropy_B":float(np.mean(ab["difference_entropy"][valid_b])),
        "best_second_gap_B":float(np.mean(ab["chi2_best_second_gap"][valid_b])),
        "full_four_fraction_A":float(np.mean(valid_a)),"full_four_fraction_B":float(np.mean(valid_b)),
        "true_pair_mass_mean":float(np.nanmean(ab["true_pair_masses"][good_b])),"cross_pair_mass_mean":float(np.nanmean(ab["cross_pair_masses"][good_b])),
        "true_pair_delta_r_mean":float(np.nanmean(ab["true_pair_delta_r"][good_b])),"cross_pair_delta_r_mean":float(np.nanmean(ab["cross_pair_delta_r"][good_b])),
        "structured_acceptance":sa["structured_sampling"]["acceptance"],"sequential_sampling":float(sampling.get("acceptance",sampling.get("phase_acceptance",1.0)))}
    payload=_event_payload(aa,ab,label,np.concatenate((valid_a,valid_b)),model,width,seed,X,names)
    filename=f"events_{model}_width_{width:.2f}_rep_{rep:02d}_seed_{seed}.npz"; np.savez_compressed(event_dir/filename,**payload)
    row["event_file"]=filename; row["event_file_bytes"]=(event_dir/filename).stat().st_size
    hist={"true_pair_masses":ab["true_pair_masses"][good_b].ravel(),"cross_pair_masses":ab["cross_pair_masses"][good_b].ravel(),
          "true_pair_delta_r":ab["true_pair_delta_r"][good_b].ravel(),"cross_pair_delta_r":ab["cross_pair_delta_r"][good_b].ravel()}
    return row,dist,hist


def aggregate(seed_df,dist_df,cfg):
    metrics=["conditional_auc","pairing_accuracy_chi2","pairing_accuracy_difference","matching_entropy_B","matching_entropy_A","difference_entropy_B","best_second_gap_B","full_four_fraction_A","full_four_fraction_B","true_pair_mass_mean","cross_pair_mass_mean","true_pair_delta_r_mean","cross_pair_delta_r_mean"]
    rows=[]
    for (model,width),g in seed_df.groupby(["model","width_ratio"],sort=False):
        row={"model":model,"width_ratio":width,"n_seeds":len(g)}
        for i,m in enumerate(metrics):
            mean,std,lo,hi=bootstrap(g[m],cfg.bootstrap_replicates,cfg.base_seed+len(rows)*100+i); row[f"{m}_mean"]=mean; row[f"{m}_std_seed"]=std; row[f"{m}_ci95_low"]=lo; row[f"{m}_ci95_high"]=hi
        rows.append(row)
    width_df=pd.DataFrame(rows); drows=[]
    for (model,width,obs,metric),g in dist_df.groupby(["model","width_ratio","observable","metric"],sort=False):
        mean,std,lo,hi=bootstrap(g["value"],cfg.bootstrap_replicates,cfg.base_seed+50000+len(drows)); drows.append({"model":model,"width_ratio":width,"observable":obs,"metric":metric,"mean":mean,"std_seed":std,"ci95_low":lo,"ci95_high":hi,"n_seeds":len(g)})
    return width_df,pd.DataFrame(drows)


def assess_indistinguishable(width_df,distance_summary):
    rows=[]
    for _,r in width_df.iterrows():
        d=distance_summary[(distance_summary["model"]==r["model"])&(distance_summary["width_ratio"]==r["width_ratio"])&(distance_summary["metric"]=="js_divergence")]
        noise_close=int(np.sum(d["mean"]<=2*np.maximum(d["std_seed"],1e-12))); needed=int(np.ceil(len(DISTANCE_OBSERVABLES)/2))
        auc_close=bool(r["conditional_auc_mean"]<=.55 and r["conditional_auc_ci95_low"]<=.52)
        pairing_close=bool(abs(r["pairing_accuracy_chi2_mean"]-1/3)<=.05)
        entropy_close=bool(r["matching_entropy_B_mean"]>=.90*np.log(3))
        distance_close=bool(noise_close>=needed)
        rows.append({"model":r["model"],"width_ratio":r["width_ratio"],"auc_close_to_half":auc_close,"pairing_close_to_chance":pairing_close,
            "entropy_close_to_log3":entropy_close,"js_distance_seed_noise_close_count":noise_close,"js_distance_required_count":needed,"distance_close":distance_close,
            "all_criteria":auc_close and pairing_close and entropy_close and distance_close})
    return pd.DataFrame(rows)


def plot_results(width_df,distance_summary,hist_store,figdir):
    for model in MODELS:
        g=width_df[width_df["model"]==model].sort_values("width_ratio"); x=g["width_ratio"]
        fig,axes=plt.subplots(2,2,figsize=(10,7),sharex=True)
        axes[0,0].errorbar(x,g["conditional_auc_mean"],yerr=g["conditional_auc_std_seed"],marker="o"); axes[0,0].axhline(.5,color="k",ls="--"); axes[0,0].set_ylabel("conditional AUC")
        axes[0,1].errorbar(x,g["pairing_accuracy_chi2_mean"],yerr=g["pairing_accuracy_chi2_std_seed"],marker="o"); axes[0,1].axhline(1/3,color="k",ls="--"); axes[0,1].set_ylabel("truth pairing accuracy")
        axes[1,0].errorbar(x,g["matching_entropy_B_mean"],yerr=g["matching_entropy_B_std_seed"],marker="o"); axes[1,0].axhline(np.log(3),color="k",ls="--"); axes[1,0].set_ylabel("B matching entropy"); axes[1,0].set_xlabel("GammaY / mY")
        axes[1,1].errorbar(x,g["best_second_gap_B_mean"],yerr=g["best_second_gap_B_std_seed"],marker="o"); axes[1,1].set_ylabel("B mean best-second chi2 gap"); axes[1,1].set_xlabel("GammaY / mY")
        fig.suptitle(model); fig.tight_layout(); fig.savefig(figdir/f"mechanism_summary_{model}.png",dpi=180); plt.close(fig)
        for metric,label in (("js_divergence","Jensen-Shannon divergence"),("wasserstein1","Wasserstein-1"),("overlap_coefficient","overlap coefficient")):
            fig,ax=plt.subplots(figsize=(8,5))
            d=distance_summary[(distance_summary["model"]==model)&(distance_summary["metric"]==metric)]
            for obs,h in d.groupby("observable"):
                h=h.sort_values("width_ratio"); ax.plot(h["width_ratio"],h["mean"],marker="o",label=obs)
            ax.set(xlabel="GammaY / mY",ylabel=label,title=f"{model}: A/B distribution distances"); ax.legend(fontsize=7,ncol=2); fig.tight_layout(); fig.savefig(figdir/f"distances_{metric}_{model}.png",dpi=180); plt.close(fig)
        widths=sorted({k[1] for k in hist_store if k[0]==model}); fig,axes=plt.subplots(3,3,figsize=(12,10));
        for ax,width in zip(axes.ravel(),widths):
            h=hist_store[(model,width)]; ax.hist(np.concatenate(h["true_pair_masses"]),bins=50,density=True,histtype="step",label="true"); ax.hist(np.concatenate(h["cross_pair_masses"]),bins=50,density=True,histtype="step",label="cross"); ax.set_title(f"width={width:g}")
        axes[0,0].legend(); fig.suptitle(f"{model}: B true/cross pair masses"); fig.tight_layout(); fig.savefig(figdir/f"true_cross_mass_{model}.png",dpi=170); plt.close(fig)
        fig,axes=plt.subplots(3,3,figsize=(12,10));
        for ax,width in zip(axes.ravel(),widths):
            h=hist_store[(model,width)]; ax.hist(np.concatenate(h["true_pair_delta_r"]),bins=50,density=True,histtype="step",label="true"); ax.hist(np.concatenate(h["cross_pair_delta_r"]),bins=50,density=True,histtype="step",label="cross"); ax.set_title(f"width={width:g}")
        axes[0,0].legend(); fig.suptitle(f"{model}: B true/cross DeltaR"); fig.tight_layout(); fig.savefig(figdir/f"true_cross_delta_r_{model}.png",dpi=170); plt.close(fig)


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--quick",action="store_true"); args=ap.parse_args(); cfg=quick_stage3_config() if args.quick else Stage3Config()
    widths=(0.0,0.4,0.6) if args.quick else WIDTHS
    for d in (OUT/"events",OUT/"tables",OUT/"figures",OUT/"logs"): d.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter(); seed_rows=[]; dist_rows=[]; hist_store={}
    total=sum(seed_count(w,cfg) for w in widths)*len(MODELS); done=0
    for model in MODELS:
        for width in widths:
            hist_store[(model,width)]={k:[] for k in ("true_pair_masses","cross_pair_masses","true_pair_delta_r","cross_pair_delta_r")}
            for rep in range(seed_count(width,cfg)):
                row,dist,hist=run_one(model,width,rep,cfg,OUT/"events"); seed_rows.append(row); dist_rows.extend(dist)
                for k,v in hist.items(): hist_store[(model,width)][k].append(v)
                done+=1; print(f"stage3 {done}/{total} {model} width={width:g} rep={rep}",flush=True)
    seed_df=pd.DataFrame(seed_rows); dist_df=pd.DataFrame(dist_rows); width_df,dsummary=aggregate(seed_df,dist_df,cfg); assessment=assess_indistinguishable(width_df,dsummary)
    seed_df.to_csv(OUT/"tables"/"seed_mechanism_metrics.csv",index=False); dist_df.to_csv(OUT/"tables"/"distance_seed_metrics.csv",index=False); width_df.to_csv(OUT/"tables"/"width_mechanism_summary.csv",index=False); dsummary.to_csv(OUT/"tables"/"distance_summary.csv",index=False); assessment.to_csv(OUT/"tables"/"indistinguishability_assessment.csv",index=False)
    plot_results(width_df,dsummary,hist_store,OUT/"figures")
    manifest=pd.DataFrame([{"file":p.name,"bytes":p.stat().st_size} for p in sorted((OUT/"events").glob("*.npz"))]); manifest.to_csv(OUT/"tables"/"event_manifest.csv",index=False)
    report={"mode":"quick" if args.quick else "full","config":cfg.__dict__,"models":list(MODELS),"widths":list(widths),"condition_seed_runs":len(seed_df),"event_files":len(manifest),"event_file_bytes":int(manifest.bytes.sum()),"distance_seed_rows":len(dist_df),"total_seconds":time.perf_counter()-start,"all_criteria_regions":assessment[assessment["all_criteria"]].to_dict("records")}
    (OUT/"logs"/"stage3_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8"); print(json.dumps(report,indent=2))


if __name__=="__main__": main()
