"""Full-size two-condition benchmark; never launches the full Stage-3 grid."""
from __future__ import annotations
import json,time
from pathlib import Path
from run_stage3 import OUT,run_one
from stage3_config import MODELS,Stage3Config


def main():
    cfg=Stage3Config(); event_dir=Path(__file__).resolve().parent.parent/"work"/"stage3_benchmark_events"; event_dir.mkdir(parents=True,exist_ok=True)
    rows=[]
    for model in MODELS:
        start=time.perf_counter(); row,dist,hist=run_one(model,.6,99,cfg,event_dir); elapsed=time.perf_counter()-start
        rows.append({"model":model,"width_ratio":.6,"seconds":elapsed,"event_file_bytes":row["event_file_bytes"],"conditional_auc":row["conditional_auc"],"distance_rows":len(dist)})
    per_model={r["model"]:r["seconds"]*140 for r in rows}; estimated=sum(per_model.values())+120
    report={"benchmark_runs":rows,"full_seed_width_runs_per_model":140,"full_seed_width_runs_total":280,
        "estimated_compute_seconds_by_model":per_model,"plot_aggregate_io_allowance_seconds":120,
        "estimated_total_seconds":estimated,"estimated_total_minutes":estimated/60,
        "estimated_event_bytes":int(sum(r["event_file_bytes"] for r in rows)/len(rows)*280)}
    (OUT/"logs").mkdir(parents=True,exist_ok=True); (OUT/"logs"/"stage3_benchmark.json").write_text(json.dumps(report,indent=2),encoding="utf-8"); print(json.dumps(report,indent=2))


if __name__=="__main__": main()
