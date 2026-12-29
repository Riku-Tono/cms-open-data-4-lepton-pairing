from __future__ import annotations

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def fmt(value):
    return "NA" if value is None else f"{value:.12g}"


def main():
    data = json.loads((HERE / "compute_summary.json").read_text(encoding="utf-8"))
    formal = data["formal"]
    comparison = formal.get("comparison") or {}
    lines = [
        "# 1:608:182137 cap-400 numerical-completion test", "",
        "## Positioning", "",
        "This is a **numerical-completion test after the preceding 12-dimensional SLSQP failure**.",
        "It is not an independently prespecified confirmation from the beginning. The predecessor artifacts remain a separate immutable failure record.", "",
        "## Result", "",
        f"- Overall status: **{data['status']}**.",
        f"- Formal status: **{formal['status']}**.",
        f"- Reproduction match: `{data['repeat_match']}`.",
        f"- pT-only reproduced z: `{fmt(formal.get('gate', {}).get('reproduced_z'))}`.",
        f"- Linear local hybrid-covariance distance: `{fmt(comparison.get('linear_distance_sigma'))}` sigma.",
        f"- Ray-boundary distance: `{fmt(comparison.get('ray_distance_sigma'))}` sigma.",
        f"- Accepted iterative distance: `{fmt(comparison.get('iterative_distance_sigma'))}` sigma.",
        f"- Final g: `{fmt(comparison.get('final_g_gev'))}` GeV.",
        f"- Relative KKT residual: `{fmt(comparison.get('kkt_relative_residual'))}`.",
        f"- SLSQP iterations: `{comparison.get('optimizer_iterations', 'NA')}`.",
        f"- SLSQP exact-score evaluations: `{comparison.get('optimizer_score_evaluations', 'NA')}`.", "",
        "## Fixed method", "",
        "Whitening and the ray-boundary warm start were inherited from the failed predecessor and are not new remedies.",
        "The same single-start SLSQP, finite-difference 12-dimensional score gradient, bounds, tolerances, and acceptance rules were retained.",
        "The only numerical change was the SLSQP exact-score cap from 300 to 400. No analytic-gradient option, alternate start, fallback, extra event, 101-event extension, or cmsRun was used.", "",
        "## Budgets and reproducibility", "",
        f"- Formal exact-score calls: {data['score_evaluations']['formal']} / {data['score_evaluations']['phase_cap']}.",
        f"- Reproduction exact-score calls: {data['score_evaluations']['reproduction']} / {data['score_evaluations']['phase_cap']}.",
        f"- New cumulative exact-score calls: {data['score_evaluations']['cumulative']} / {data['score_evaluations']['cumulative_cap']}.",
        f"- Compute wall time: {data['wall_seconds']:.6f} / {data['wall_cap_seconds']:.0f} s.",
        "- `score_ledger.jsonl` was persisted before each counted call.",
        "- REPORT rendering reads stored files only and performs no exact-score evaluation.", "",
        "## Interpretation limit", "",
        "Any accepted distance remains a local hybrid-covariance sensitivity. It is not a complete detector covariance, a global shortest distance, or a measured probability of incorrect pairing.", "",
    ]
    (HERE / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    names = [p.name for p in HERE.iterdir() if p.is_file() and p.name != "artifact_sha256.txt"]
    for sub in ("formal", "reproduction"):
        directory = HERE / sub
        if directory.exists():
            names.extend(f"{sub}/{p.name}" for p in directory.iterdir() if p.is_file())
    names = sorted(names)
    (HERE / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(HERE / name)}  {name}" for name in names) + "\n", encoding="ascii"
    )
    print(json.dumps({"report_rendered": True, "files_hashed": len(names), "exact_score_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
