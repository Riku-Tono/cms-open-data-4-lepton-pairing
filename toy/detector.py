"""Configurable detector response for massless final-state particles."""
from __future__ import annotations
import numpy as np
from config import DetectorConfig

EPS = 1e-12


def pt_eta_phi(p4: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    px, py, pz = p4[..., 1], p4[..., 2], p4[..., 3]
    pt = np.hypot(px, py)
    phi = np.arctan2(py, px)
    eta = np.arcsinh(pz / np.maximum(pt, EPS))
    return pt, eta, phi


def apply_detector(p4: np.ndarray, cfg: DetectorConfig,
                   rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Smear E and direction, then reconstruct massless four-vectors.

    Returns measured p4 and a boolean observed mask. Random draws are made for
    all particles regardless of later cuts, keeping detector logic symmetric.
    """
    p4 = np.asarray(p4, dtype=float)
    energy = np.maximum(p4[..., 0], EPS)
    direction = p4[..., 1:] / np.maximum(np.linalg.norm(p4[..., 1:], axis=-1)[..., None], EPS)
    if cfg.energy_resolution:
        rel_sigma = np.sqrt(cfg.resolution_a**2 / np.maximum(energy, EPS) + cfg.resolution_b**2)
        measured_e = np.maximum(energy * (1.0 + rng.normal(size=energy.shape)*rel_sigma), EPS)
    else:
        measured_e = energy.copy()
    if cfg.angular_resolution and cfg.angular_sigma > 0:
        noise = rng.normal(scale=cfg.angular_sigma, size=direction.shape)
        # Remove the longitudinal component: first-order angular perturbation.
        noise -= np.sum(noise*direction, axis=-1)[..., None]*direction
        direction = direction + noise
        direction /= np.maximum(np.linalg.norm(direction, axis=-1)[..., None], EPS)
    measured = np.concatenate((measured_e[..., None], measured_e[..., None]*direction), axis=-1)
    pt, eta, _ = pt_eta_phi(measured)
    observed = np.ones(energy.shape, dtype=bool)
    efficiency_draw = rng.random(energy.shape)
    missing_draw = rng.random(energy.shape)
    if cfg.efficiency_effect:
        observed &= efficiency_draw < cfg.efficiency
    if cfg.missing_effect:
        observed &= missing_draw >= cfg.missing_rate
    if cfg.acceptance_cut:
        observed &= np.abs(eta) < cfg.eta_max
    if cfg.pt_cut:
        observed &= pt > cfg.pt_min
    measured[~observed] = 0.0
    return measured, observed
