from __future__ import annotations

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def value(item, key):
    result = item.get(key) if item else None
    return "NA" if result is None else f"{result:.12g}" if isinstance(result, (int, float)) else str(result)


def main():
    data = json.loads((HERE / "compute_summary.json").read_text(encoding="utf-8"))
    formal = data.get("formal") or {}
    lines = [
        "# 1:608:182137 analytic-Jacobian numerical-completion test", "", "## Positioning", "",
        "This is a **numerical-completion test using an analytic Jacobian after the preceding failure**.",
        "It is not an independently prespecified confirmation from the beginning. The predecessor remains an immutable failure record.", "",
        "## Result", "", f"- Overall status: **{data['status']}**.",
        f"- Debug analytic-gradient validation: **{data['debug']['status']}**.",
        f"- Formal status: **{formal.get('status', 'not run')}**.",
        f"- Reproduction match: `{data['repeat_match']}`.",
        f"- pT-only reproduced z: `{value(formal.get('pt_only_gate') or {}, 'reproduced_z')}`.",
        f"- Linear local hybrid-covariance distance: `{value(formal, 'linear_distance_sigma')}` sigma.",
        f"- Ray-boundary distance: `{value(formal, 'ray_distance_sigma')}` sigma.",
        f"- Accepted iterative distance: `{value(formal, 'iterative_distance_sigma')}` sigma.",
        f"- Relative iterative-minus-linear difference: `{value(formal, 'relative_iterative_minus_linear')}`.",
        f"- Final g: `{value(formal, 'final_g_gev')}` GeV.",
        f"- Relative analytic-KKT residual: `{value(formal, 'kkt_relative_residual')}`.",
        f"- SLSQP iterations / score evaluations: `{formal.get('optimizer_iterations', 'NA')}` / `{formal.get('optimizer_score_evaluations', 'NA')}`.", "",
        "## Method and validation", "",
        "Whitening and the finite-difference ray-boundary warm start were inherited from the predecessor and are not new remedies.",
        "The new element is the exact stored-mass, piecewise-active 12-dimensional analytic constraint Jacobian in `(ln pT, eta, phi)` coordinates.",
        "It was checked against component-wise central finite differences at the origin, half-ray, saved-ray, and accepted endpoint, plus fixed directional derivatives. No finite-difference fallback was permitted.", "",
        "## Budgets", "",
        f"- Debug: {data['score_evaluations']['debug']} / {data['score_evaluations']['caps']['debug']} exact-score calls.",
        f"- Formal: {data['score_evaluations']['formal']} / {data['score_evaluations']['caps']['formal']}.",
        f"- Reproduction: {data['score_evaluations']['reproduction']} / {data['score_evaluations']['caps']['reproduction']}.",
        f"- New cumulative: {data['score_evaluations']['cumulative']} / {data['score_evaluations']['caps']['cumulative']}.",
        f"- Compute wall time: {data['wall_seconds']:.6f} / {data['wall_cap_seconds']:.0f} s.",
        "- REPORT rendering reads stored results only and performs zero exact-score calls.", "",
        "## Interpretation limit", "",
        "Any accepted distance is a local hybrid-covariance sensitivity. It is not a complete detector covariance, a global shortest distance, or a measured pairing-error probability.", "",
    ]
    (HERE / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    names = sorted(p.name for p in HERE.iterdir() if p.is_file() and p.name != "artifact_sha256.txt")
    (HERE / "artifact_sha256.txt").write_text("\n".join(f"{sha256(HERE/name)}  {name}" for name in names) + "\n", encoding="ascii")
    print(json.dumps({"report_rendered": True, "files_hashed": len(names), "exact_score_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
