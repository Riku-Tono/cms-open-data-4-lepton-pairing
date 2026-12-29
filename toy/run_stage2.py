"""Run stage-2 without modifying stage-1 outputs."""
from __future__ import annotations
import argparse,json,os,time
from pathlib import Path
HERE=Path(__file__).resolve().parent; os.environ.setdefault("MPLBACKEND","Agg"); os.environ.setdefault("MPLCONFIGDIR",str(HERE/".mplconfig"))
from stage2_analysis import plot_stage2,run_rare_signal,run_repeated_scans
from stage2_config import Stage2Config,quick_stage2_config


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--quick",action="store_true"); ap.add_argument("--benchmark-only",action="store_true"); args=ap.parse_args()
    cfg=quick_stage2_config() if args.quick else Stage2Config(); out=HERE/"outputs_stage2"
    for d in (out/"figures",out/"tables",out/"logs"): d.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter(); raw,summary=run_repeated_scans(cfg,out,quick=args.quick); scan_seconds=time.perf_counter()-start
    rare_rows=0
    if not args.benchmark_only: rare_rows=len(run_rare_signal(cfg,out,quick=args.quick)); plot_stage2(summary,out)
    report={"mode":"quick" if args.quick else "full","config":cfg.__dict__,"scan_conditions":int(raw["condition"].nunique()),"scan_rows":len(raw),"rare_rows":rare_rows,"scan_seconds":scan_seconds,"total_seconds":time.perf_counter()-start,
            "conditional_min_mean_auc":float(summary[summary["mode"]=="conditional"]["mean_auc"].min()),"domain_shift_min_mean_auc":float(summary[summary["mode"]=="domain_shift"]["mean_auc"].min())}
    (out/"logs"/"stage2_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8"); print(json.dumps(report,indent=2))


if __name__=="__main__": main()
