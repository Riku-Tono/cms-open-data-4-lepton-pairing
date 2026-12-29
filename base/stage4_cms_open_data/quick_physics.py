"""Pure reconstruction helpers for the Stage 4 CMS quick analysis."""

from __future__ import annotations

import itertools
import math
from typing import Iterable


MZ = 91.2
SCORE_SIGMA = 10.0
SOFTMAX_TEMPERATURE = 1.0


def _p4(lepton: dict[str, object]) -> tuple[float, float, float, float]:
    pt = float(lepton["pt"])
    eta = float(lepton["eta"])
    phi = float(lepton["phi"])
    mass = float(lepton["mass"])
    px = pt * math.cos(phi)
    py = pt * math.sin(phi)
    pz = pt * math.sinh(eta)
    energy = math.sqrt(max(px * px + py * py + pz * pz + mass * mass, 0.0))
    return energy, px, py, pz


def _sum_p4(leptons: Iterable[dict[str, object]]) -> tuple[float, float, float, float]:
    energy = px = py = pz = 0.0
    for lepton in leptons:
        e_i, px_i, py_i, pz_i = _p4(lepton)
        energy += e_i
        px += px_i
        py += py_i
        pz += pz_i
    return energy, px, py, pz


def mass_from_p4(p4: tuple[float, float, float, float]) -> float:
    energy, px, py, pz = p4
    mass2 = energy * energy - px * px - py * py - pz * pz
    return math.sqrt(max(mass2, 0.0))


def invariant_mass(leptons: Iterable[dict[str, object]]) -> float:
    return mass_from_p4(_sum_p4(leptons))


def delta_phi(phi1: float, phi2: float) -> float:
    return (phi1 - phi2 + math.pi) % (2.0 * math.pi) - math.pi


def delta_r(first: dict[str, object], second: dict[str, object]) -> float:
    deta = float(first["eta"]) - float(second["eta"])
    dphi = delta_phi(float(first["phi"]), float(second["phi"]))
    return math.hypot(deta, dphi)


def lepton_key(lepton: dict[str, object]) -> tuple[object, ...]:
    return (
        str(lepton["flavor"]),
        int(lepton["charge"]),
        -float(lepton["pt"]),
        float(lepton["eta"]),
        float(lepton["phi"]),
        int(lepton["source_index"]),
    )


def is_ossf(first: dict[str, object], second: dict[str, object]) -> bool:
    return (
        first["flavor"] == second["flavor"]
        and int(first["charge"]) + int(second["charge"]) == 0
    )


def _pair_key(pair: tuple[dict[str, object], dict[str, object]]) -> tuple[object, ...]:
    return tuple(sorted((lepton_key(pair[0]), lepton_key(pair[1]))))


def enumerate_ossf_matchings(
    leptons: list[dict[str, object]],
) -> list[dict[str, object]]:
    if len(leptons) != 4:
        raise ValueError("A complete matching requires exactly four leptons")
    ordered = sorted(leptons, key=lepton_key)
    partitions = (
        ((0, 1), (2, 3)),
        ((0, 2), (1, 3)),
        ((0, 3), (1, 2)),
    )
    records: list[dict[str, object]] = []
    for first_indices, second_indices in partitions:
        pair_a = (ordered[first_indices[0]], ordered[first_indices[1]])
        pair_b = (ordered[second_indices[0]], ordered[second_indices[1]])
        if not (is_ossf(*pair_a) and is_ossf(*pair_b)):
            continue
        mass_a = invariant_mass(pair_a)
        mass_b = invariant_mass(pair_b)
        distance_a = abs(mass_a - MZ)
        distance_b = abs(mass_b - MZ)
        if (distance_a, mass_a, _pair_key(pair_a)) <= (
            distance_b,
            mass_b,
            _pair_key(pair_b),
        ):
            z1_pair, z2_pair = pair_a, pair_b
            mz1, mz2 = mass_a, mass_b
        else:
            z1_pair, z2_pair = pair_b, pair_a
            mz1, mz2 = mass_b, mass_a
        distance = abs(mz1 - MZ)
        records.append(
            {
                "mZ1": mz1,
                "mZ2": mz2,
                "z1_distance": distance,
                "official_z1_score": (distance / SCORE_SIGMA) ** 2,
                "z1_pair": tuple(lepton_key(item) for item in z1_pair),
                "z2_pair": tuple(lepton_key(item) for item in z2_pair),
                "z1_delta_r": delta_r(*z1_pair),
                "z2_delta_r": delta_r(*z2_pair),
                "passes_z_windows": 40.0 < mz1 < 120.0 and 12.0 < mz2 < 120.0,
            }
        )
    records.sort(
        key=lambda item: (
            float(item["z1_distance"]),
            abs(float(item["mZ2"]) - MZ),
            item["z1_pair"],
            item["z2_pair"],
        )
    )
    for rank, record in enumerate(records, start=1):
        record["official_score_rank"] = rank
    return records


def matching_summary(matchings: list[dict[str, object]]) -> dict[str, float | None]:
    if not matchings:
        raise ValueError("At least one matching is required")
    scores = [float(item["official_z1_score"]) for item in matchings]
    minimum = min(scores)
    weights = [math.exp(-(score - minimum) / SOFTMAX_TEMPERATURE) for score in scores]
    normalizer = sum(weights)
    probabilities = [weight / normalizer for weight in weights]
    entropy = -sum(p * math.log(p) for p in probabilities if p > 0.0)
    for matching, probability in zip(matchings, probabilities, strict=True):
        matching["softmax_probability"] = probability
    if len(matchings) > 1:
        gap = float(matchings[1]["z1_distance"]) - float(matchings[0]["z1_distance"])
        score_gap = float(matchings[1]["official_z1_score"]) - float(
            matchings[0]["official_z1_score"]
        )
        second_score: float | None = float(matchings[1]["official_z1_score"])
    else:
        gap = None
        score_gap = None
        second_score = None
    return {
        "best_score": float(matchings[0]["official_z1_score"]),
        "second_score": second_score,
        "best_second_z1_distance_gap": gap,
        "score_gap": score_gap,
        "matching_entropy": entropy,
    }


def _passes_leading(leptons: list[dict[str, object]], channel: str) -> bool:
    if channel == "4mu":
        pts = sorted((float(item["pt"]) for item in leptons), reverse=True)
        return pts[0] > 20.0 and pts[1] > 10.0
    if channel == "4e":
        pts = sorted((float(item["pt"]) for item in leptons), reverse=True)
        return pts[0] > 20.0 and pts[1] > 10.0
    if channel == "2e2mu":
        muon_pts = sorted(
            (float(item["pt"]) for item in leptons if item["flavor"] == "mu"),
            reverse=True,
        )
        electron_pts = sorted(
            (float(item["pt"]) for item in leptons if item["flavor"] == "e"),
            reverse=True,
        )
        return (muon_pts[0] > 20.0 and muon_pts[1] > 10.0) or (
            electron_pts[0] > 20.0 and electron_pts[1] > 10.0
        )
    raise ValueError(f"Unknown channel: {channel}")


def _passes_all_delta_r(leptons: list[dict[str, object]]) -> bool:
    return all(delta_r(first, second) > 0.02 for first, second in itertools.combinations(leptons, 2))


def _quadruplets(
    muons: list[dict[str, object]], electrons: list[dict[str, object]], channel: str
) -> Iterable[list[dict[str, object]]]:
    if channel == "4mu":
        yield from (list(items) for items in itertools.combinations(muons, 4))
    elif channel == "4e":
        yield from (list(items) for items in itertools.combinations(electrons, 4))
    elif channel == "2e2mu":
        for muon_pair in itertools.combinations(muons, 2):
            for electron_pair in itertools.combinations(electrons, 2):
                yield list(muon_pair + electron_pair)
    else:
        raise ValueError(f"Unknown channel: {channel}")


def reconstruct_channel(
    muons: list[dict[str, object]], electrons: list[dict[str, object]], channel: str
) -> dict[str, object]:
    stages = {
        "composition": False,
        "leading_pt": False,
        "delta_r": False,
        "ossf_matching": False,
        "z_windows": False,
    }
    candidates: list[dict[str, object]] = []
    for quadruplet in _quadruplets(muons, electrons, channel):
        stages["composition"] = True
        quadruplet = sorted(quadruplet, key=lepton_key)
        if not _passes_leading(quadruplet, channel):
            continue
        stages["leading_pt"] = True
        if not _passes_all_delta_r(quadruplet):
            continue
        stages["delta_r"] = True
        matchings = enumerate_ossf_matchings(quadruplet)
        if not matchings:
            continue
        stages["ossf_matching"] = True
        passing = [item for item in matchings if bool(item["passes_z_windows"])]
        if not passing:
            continue
        stages["z_windows"] = True
        summary = matching_summary(matchings)
        primary = passing[0]
        candidates.append(
            {
                "channel": channel,
                "leptons": quadruplet,
                "matchings": matchings,
                "primary_matching": primary,
                "m4l": invariant_mass(quadruplet),
                **summary,
            }
        )
    candidates.sort(
        key=lambda item: (
            float(item["primary_matching"]["z1_distance"]),
            abs(float(item["primary_matching"]["mZ2"]) - MZ),
            tuple(lepton_key(lepton) for lepton in item["leptons"]),
        )
    )
    return {"stages": stages, "candidate": candidates[0] if candidates else None}


def independent_m4l_from_matching(candidate: dict[str, object]) -> float:
    primary = candidate["primary_matching"]
    key_to_lepton = {lepton_key(item): item for item in candidate["leptons"]}
    first_pair = [key_to_lepton[key] for key in primary["z1_pair"]]
    second_pair = [key_to_lepton[key] for key in primary["z2_pair"]]
    first = _sum_p4(first_pair)
    second = _sum_p4(second_pair)
    return mass_from_p4(tuple(a + b for a, b in zip(first, second, strict=True)))
