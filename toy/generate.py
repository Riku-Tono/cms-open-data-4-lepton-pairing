"""Physically consistent generators for direct and sequential decays."""
from __future__ import annotations
import numpy as np
from config import PhysicsConfig
from kinematics import boost, invariant_mass, rambo_massless, two_body_decay


def sample_parent_p4(n: int, cfg: PhysicsConfig, rng: np.random.Generator) -> np.ndarray:
    if cfg.parent_pt_scale <= 0 and cfg.parent_rapidity_sigma <= 0:
        return np.tile([cfg.m_x, 0.0, 0.0, 0.0], (n, 1))
    pt = rng.exponential(max(cfg.parent_pt_scale, 0.0), n) if cfg.parent_pt_scale > 0 else np.zeros(n)
    phi = rng.uniform(0.0, 2*np.pi, n)
    rapidity = rng.normal(0.0, max(cfg.parent_rapidity_sigma, 0.0), n)
    mt = np.sqrt(cfg.m_x**2 + pt**2)
    return np.column_stack((mt*np.cosh(rapidity), pt*np.cos(phi), pt*np.sin(phi), mt*np.sinh(rapidity)))


def _sample_intermediate_masses(n: int, cfg: PhysicsConfig,
                                rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    if cfg.gamma_y_over_m_y <= 0:
        fixed = np.full(n, cfg.m_y)
        return fixed.copy(), fixed.copy()
    gamma = cfg.gamma_y_over_m_y * cfg.m_y
    out1 = np.empty(n); out2 = np.empty(n); filled = 0
    # Truncated non-relativistic Breit-Wigner; truncation is explicit and avoids
    # unphysical negative masses or m1+m2 >= mX.
    while filled < n:
        batch = max(1024, 2*(n-filled))
        u = np.clip(rng.random((batch, 2)), 1e-9, 1-1e-9)
        cand = cfg.m_y + 0.5*gamma*np.tan(np.pi*(u-0.5))
        ok = (cand[:, 0] > 0) & (cand[:, 1] > 0) & (cand.sum(axis=1) < cfg.m_x)
        accepted = cand[ok][:n-filled]
        k = len(accepted)
        out1[filled:filled+k], out2[filled:filled+k] = accepted[:, 0], accepted[:, 1]
        filled += k
    return out1, out2


def generate_direct(n: int, cfg: PhysicsConfig, rng: np.random.Generator) -> dict:
    parent = sample_parent_p4(n, cfg, rng)
    final_rest = rambo_massless(n, 4, cfg.m_x, rng)
    beta = parent[:, 1:] / parent[:, :1]
    final = boost(final_rest, beta[:, None, :])
    return {"p4": final, "parent_p4": parent, "truth_group": np.tile([0, 0, 1, 1], (n, 1)),
            "intermediate_masses": np.full((n, 2), np.nan), "hypothesis": np.zeros(n, dtype=np.int8)}


def generate_sequential(n: int, cfg: PhysicsConfig, rng: np.random.Generator) -> dict:
    parent = sample_parent_p4(n, cfg, rng)
    m1, m2 = _sample_intermediate_masses(n, cfg, rng)
    y1, y2 = two_body_decay(parent, m1, m2, rng)
    p1, p2 = two_body_decay(y1, 0.0, 0.0, rng)
    p3, p4 = two_body_decay(y2, 0.0, 0.0, rng)
    final = np.stack((p1, p2, p3, p4), axis=1)
    return {"p4": final, "parent_p4": parent, "truth_group": np.tile([0, 0, 1, 1], (n, 1)),
            "intermediate_masses": np.column_stack((m1, m2)), "hypothesis": np.ones(n, dtype=np.int8)}


def permute_particles(sample: dict, rng: np.random.Generator) -> dict:
    """Randomize observed particle numbering identically for both hypotheses."""
    n = len(sample["p4"])
    order = np.argsort(rng.random((n, 4)), axis=1)
    rows = np.arange(n)[:, None]
    out = dict(sample)
    out["p4"] = sample["p4"][rows, order]
    out["truth_group"] = sample["truth_group"][rows, order]
    out["permutation"] = order
    return out


def diagnostics(sample: dict) -> dict:
    total = sample["p4"].sum(axis=1)
    residual = total - sample["parent_p4"]
    shell = sample["p4"][..., 0]**2 - np.sum(sample["p4"][..., 1:]**2, axis=-1)
    return {"max_conservation_abs_gev": float(np.max(np.abs(residual))),
            "max_mass_shell_abs_gev2": float(np.max(np.abs(shell))),
            "parent_mass_max_abs_gev": float(np.max(np.abs(invariant_mass(total) - invariant_mass(sample["parent_p4"]))))}
