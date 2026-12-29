"""Target-free geometry, scoring, covariance, and input-join kernel for Stage P."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import uproot


MZ = 91.2
PAIRINGS = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))
DIRECTION_COMPONENT_TOL = 1e-3
DIRECTION_DR_TOL = 1.5e-3
TIE_TOL_GEV = 1e-8


def wrap_phi(value):
    return (value + np.pi) % (2 * np.pi) - np.pi


def valid_pairings(rows: pd.DataFrame):
    return [
        pairing
        for pairing in PAIRINGS
        if all(
            int(rows.iloc[i].reco_type) == int(rows.iloc[j].reco_type)
            and int(rows.iloc[i].reco_charge) == -int(rows.iloc[j].reco_charge)
            for i, j in pairing
        )
    ]


def four_vectors(pt, eta, phi, mass):
    px = pt * np.cos(phi)
    py = pt * np.sin(phi)
    pz = pt * np.sinh(eta)
    energy = np.sqrt(np.maximum(0.0, px * px + py * py + pz * pz + mass * mass))
    return energy, px, py, pz


def pair_mass(pt, eta, phi, mass, pair):
    energy, px, py, pz = four_vectors(pt, eta, phi, mass)
    i, j = pair
    mass2 = (
        (energy[i] + energy[j]) ** 2
        - (px[i] + px[j]) ** 2
        - (py[i] + py[j]) ** 2
        - (pz[i] + pz[j]) ** 2
    )
    return math.sqrt(max(0.0, float(mass2)))


def matching_score(pt, eta, phi, mass, pairing):
    masses = [pair_mass(pt, eta, phi, mass, pair) for pair in pairing]
    scores = [abs(value - MZ) for value in masses]
    active = int(np.argmin(scores))
    return float(scores[active]), active, masses


def track_covariance_to_x(cov5, qoverp, lam):
    cov5 = np.asarray(cov5, float).reshape(5, 5)
    jacobian = np.zeros((3, 5))
    jacobian[0, 0] = -1.0 / qoverp
    jacobian[0, 1] = -math.tan(lam)
    jacobian[1, 1] = 1.0 / math.cos(lam)
    jacobian[2, 2] = 1.0
    return jacobian @ cov5 @ jacobian.T


def block_diagonal(blocks):
    size = sum(block.shape[0] for block in blocks)
    matrix = np.zeros((size, size), dtype=float)
    offset = 0
    for block in blocks:
        width = block.shape[0]
        matrix[offset : offset + width, offset : offset + width] = block
        offset += width
    return matrix


def load_root_truth_join(root_input: Path, truth_input: Path, events):
    truth = pd.read_csv(truth_input)
    truth["event_id"] = (
        truth.run.astype(str)
        + ":"
        + truth.luminosityBlock.astype(str)
        + ":"
        + truth.event.astype(str)
    )
    selected = []
    for event_id in events:
        group = (
            truth[truth.event_id == event_id]
            .sort_values(["reco_type", "reco_index"])
            .reset_index(drop=True)
        )
        if len(group) != 4:
            raise RuntimeError(f"{event_id}: expected exactly four selected leptons")
        group["lepton_slot"] = np.arange(4)
        selected.append(group)
    selected_frame = pd.concat(selected, ignore_index=True)

    arrays = uproot.open(root_input)["audit/objects"].arrays(library="np")
    root = pd.DataFrame(
        {key: list(value) if value.ndim > 1 else value for key, value in arrays.items()}
    )
    root["event_id"] = (
        root.run.astype(str)
        + ":"
        + root.luminosityBlock.astype(str)
        + ":"
        + root.event.astype(str)
    )
    root = root[root.event_id.isin(events)].copy()
    rows = selected_frame.merge(
        root,
        left_on=["event_id", "reco_type", "reco_index"],
        right_on=["event_id", "object_type", "reco_index"],
        suffixes=("_saved", "_audit"),
        validate="one_to_one",
    ).sort_values(["event_id", "lepton_slot"]).reset_index(drop=True)
    expected_rows = 4 * len(events)
    if len(rows) != expected_rows or not rows.groupby("event_id").size().eq(4).all():
        raise RuntimeError("ROOT/truth join mismatch")
    return rows


def hybrid_covariance(rows: pd.DataFrame, events):
    audit_rows, direction_rows, matrices, statuses = [], [], {}, {}
    for event_id in events:
        group = (
            rows[rows.event_id == event_id]
            .sort_values("lepton_slot")
            .reset_index(drop=True)
        )
        blocks, reasons = [], []
        for _, row in group.iterrows():
            track = track_covariance_to_x(
                row.track_covariance, float(row.track_qoverp), float(row.track_lambda)
            )
            delta_eta = float(row.candidate_eta - row.track_eta)
            delta_phi = float(wrap_phi(row.candidate_phi - row.track_phi))
            delta_r = math.hypot(delta_eta, delta_phi)
            direction_pass = (
                abs(delta_eta) <= DIRECTION_COMPONENT_TOL
                and abs(delta_phi) <= DIRECTION_COMPONENT_TOL
                and delta_r <= DIRECTION_DR_TOL
            )
            if int(row.reco_type) == 13:
                block = track
                source = "muon_best_track_full_3x3"
            else:
                error = float(row.electron_candidate_p4_error)
                block = np.zeros((3, 3))
                if math.isfinite(error) and error > 0.0:
                    block[0, 0] = (error / float(row.candidate_p)) ** 2
                else:
                    reasons.append(f"slot {int(row.lepton_slot)} missing candidate-P4 error")
                block[1:, 1:] = track[1:, 1:]
                source = "electron_candidate_scale_plus_gsf_angular_2x2"
                direction_rows.append(
                    {
                        "event_id": event_id,
                        "lepton_slot": int(row.lepton_slot),
                        "delta_eta": delta_eta,
                        "delta_phi_wrapped": delta_phi,
                        "delta_r": delta_r,
                        "pass": direction_pass,
                    }
                )
                if not direction_pass:
                    reasons.append(
                        f"slot {int(row.lepton_slot)} candidate-GSF direction mismatch"
                    )
            eigenvalues = np.linalg.eigvalsh(block)
            positive = bool(np.all(eigenvalues > 0.0))
            if not positive:
                reasons.append(
                    f"slot {int(row.lepton_slot)} covariance not positive definite"
                )
            blocks.append(block)
            audit_rows.append(
                {
                    "scope": "lepton_block",
                    "event_id": event_id,
                    "lepton_slot": int(row.lepton_slot),
                    "source": source,
                    "symmetric": bool(np.allclose(block, block.T, atol=1e-14, rtol=0)),
                    "positive_definite": positive,
                    "min_eigenvalue": float(eigenvalues.min()),
                    "max_eigenvalue": float(eigenvalues.max()),
                    "condition_number": float(np.linalg.cond(block)),
                }
            )
        sigma = block_diagonal(blocks)
        eigenvalues = np.linalg.eigvalsh(sigma)
        positive = bool(np.all(eigenvalues > 0.0))
        if not positive:
            reasons.append("12x12 covariance not positive definite")
        matrices[event_id] = sigma
        statuses[event_id] = {"pass": not reasons, "reasons": reasons}
        audit_rows.append(
            {
                "scope": "event_12x12",
                "event_id": event_id,
                "lepton_slot": -1,
                "source": "block_diagonal_hybrid",
                "symmetric": bool(np.allclose(sigma, sigma.T, atol=1e-14, rtol=0)),
                "positive_definite": positive,
                "min_eigenvalue": float(eigenvalues.min()),
                "max_eigenvalue": float(eigenvalues.max()),
                "condition_number": float(np.linalg.cond(sigma)),
            }
        )
    return (
        pd.DataFrame(audit_rows),
        pd.DataFrame(direction_rows),
        matrices,
        statuses,
    )


def analytic_state(model, delta):
    if model.baseline is None or model.other is None:
        raise RuntimeError("origin evaluation must fix matching order first")
    displacement = np.asarray(delta, float).reshape(4, 3)
    pt = model.pt0 * np.exp(displacement[:, 0])
    eta = model.eta0 + displacement[:, 1]
    phi = wrap_phi(model.phi0 + displacement[:, 2])
    energy, px, py, pz = four_vectors(pt, eta, phi, model.mass)
    matchings = []
    for pairing in model.pairings:
        items = []
        for pair in pairing:
            i, j = pair
            total_e = energy[i] + energy[j]
            total_px = px[i] + px[j]
            total_py = py[i] + py[j]
            total_pz = pz[i] + pz[j]
            mass2 = (
                total_e * total_e
                - total_px * total_px
                - total_py * total_py
                - total_pz * total_pz
            )
            if not math.isfinite(float(mass2)) or mass2 <= 0.0:
                raise RuntimeError("non-positive or non-finite pair mass")
            value = math.sqrt(float(mass2))
            gradient = np.zeros(12)
            for lepton in pair:
                derivatives = (
                    (
                        pt[lepton] ** 2 * math.cosh(float(eta[lepton])) ** 2 / energy[lepton],
                        px[lepton],
                        py[lepton],
                        pz[lepton],
                    ),
                    (
                        pt[lepton] ** 2
                        * math.sinh(float(eta[lepton]))
                        * math.cosh(float(eta[lepton]))
                        / energy[lepton],
                        0.0,
                        0.0,
                        pt[lepton] * math.cosh(float(eta[lepton])),
                    ),
                    (0.0, -py[lepton], px[lepton], 0.0),
                )
                for coordinate, (de, dpx, dpy, dpz) in enumerate(derivatives):
                    gradient[3 * lepton + coordinate] = (
                        total_e * de
                        - total_px * dpx
                        - total_py * dpy
                        - total_pz * dpz
                    ) / value
            score = abs(value - MZ)
            if score <= TIE_TOL_GEV:
                raise RuntimeError("mass is at the absolute-value cusp")
            sign = 1.0 if value > MZ else -1.0
            items.append({"score": score, "gradient": sign * gradient})
        scores = [item["score"] for item in items]
        active = int(np.argmin(scores))
        matchings.append(
            {
                "active": active,
                "gap": float(max(scores) - min(scores)),
                "item": items[active],
            }
        )
    baseline = matchings[model.baseline]
    other = matchings[model.other]
    return (
        float(other["item"]["score"] - baseline["item"]["score"]),
        other["item"]["gradient"] - baseline["item"]["gradient"],
        (baseline["active"], other["active"]),
        (baseline["gap"], other["gap"]),
    )
