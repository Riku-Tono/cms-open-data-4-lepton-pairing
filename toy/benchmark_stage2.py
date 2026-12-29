"""Full-size single-condition benchmark; does not launch the full scan."""
from __future__ import annotations
import json,time
from pathlib import Path
from sklearn.metrics import roc_auc_score
from models import split_indices
from stage2_analysis import (Condition,make_class_features,make_dataset,new_rf,
                             retarget_assumed_mass)
from stage2_config import Stage2Config


def timed(fn):
    start=time.perf_counter(); value=fn(); return value,time.perf_counter()-start


def main():
    cfg=Stage2Config(); seed=cfg.base_seed; baseline=Condition("baseline"); hard=Condition("width",width_ratio=.6)
    base,t_base=timed(lambda:make_dataset(cfg.events_per_class,seed,baseline,cfg,150.))
    X0,y0,names,_,_,_=base; sp0=split_indices(y0,seed)
    model,t_base_fit=timed(lambda:new_rf(cfg,seed).fit(X0[sp0["train"]],y0[sp0["train"]]))
    target,t_target=timed(lambda:make_dataset(cfg.events_per_class,seed+1,hard,cfg,150.))
    Xt,yt,tnames,_,tp4,_=target; spt=split_indices(yt,seed+1)
    conditional,t_cond_fit=timed(lambda:new_rf(cfg,seed+1).fit(Xt[spt["train"]],yt[spt["train"]]))
    auc_c=roc_auc_score(yt[spt["test"]],conditional.predict_proba(Xt[spt["test"]])[:,1]); auc_d=roc_auc_score(yt,model.predict_proba(Xt)[:,1])
    _,t_rare_bg=timed(lambda:make_class_features(10_000,seed+2,baseline,cfg,150.,0))
    _,t_rare_sig=timed(lambda:make_class_features(5_000,seed+3,baseline,cfg,150.,1))
    # Scan estimate: per seed one baseline + 42 targets/fits; rare generation is
    # extrapolated linearly to 100k/50k and includes one extra baseline fit.
    scan_est=cfg.seeds*(t_base+t_base_fit+42*(t_target+t_cond_fit))
    rare_est=cfg.seeds*(10*t_rare_bg+10*t_rare_sig+t_base+t_base_fit)
    report={"events_per_class":cfg.events_per_class,"rf_trees":cfg.rf_trees,"base_dataset_seconds":t_base,"base_fit_seconds":t_base_fit,
            "hard_target_dataset_seconds":t_target,"conditional_fit_seconds":t_cond_fit,"benchmark_conditional_auc":auc_c,"benchmark_domain_auc":auc_d,
            "rare_A_10000_seconds":t_rare_bg,"rare_B_5000_seconds":t_rare_sig,"estimated_full_scan_seconds":scan_est,
            "estimated_full_rare_seconds":rare_est,"estimated_total_seconds":scan_est+rare_est,"estimated_total_minutes":(scan_est+rare_est)/60,
            "full_condition_seed_pairs":42*cfg.seeds,"full_conditional_models":42*cfg.seeds,"full_base_and_rare_models":2*cfg.seeds}
    out=Path(__file__).resolve().parent/"outputs_stage2"/"logs"; out.mkdir(parents=True,exist_ok=True); (out/"stage2_benchmark.json").write_text(json.dumps(report,indent=2),encoding="utf-8"); print(json.dumps(report,indent=2))


if __name__=="__main__": main()
