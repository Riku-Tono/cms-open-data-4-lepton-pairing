"""Relativistic kinematics with four-vectors ordered as (E, px, py, pz)."""
from __future__ import annotations

import numpy as np

EPS = 1.0e-12


def mass2(p4: np.ndarray) -> np.ndarray:
    """Minkowski norm squared, without clipping (useful for diagnostics)."""
    p4 = np.asarray(p4, dtype=float)
    return p4[..., 0] ** 2 - np.sum(p4[..., 1:] ** 2, axis=-1)


def invariant_mass(p4: np.ndarray) -> np.ndarray:
    """Numerically safe invariant mass; tiny negative roundoff is clipped."""
    return np.sqrt(np.maximum(mass2(p4), 0.0))


def boost(p4: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """Active Lorentz boost by arbitrary velocity beta (c=1).

    Uses E' = gamma(E + beta.p). Passing -beta performs the inverse boost.
    beta may be shape (3,) or broadcast against p4[..., 1:].
    """
    p4 = np.asarray(p4, dtype=float)
    beta = np.asarray(beta, dtype=float)
    b2 = np.sum(beta * beta, axis=-1)
    if np.any(b2 >= 1.0):
        raise ValueError("Lorentz boost requires |beta| < 1")
    gamma = 1.0 / np.sqrt(np.maximum(1.0 - b2, EPS))
    bp = np.sum(p4[..., 1:] * beta, axis=-1)
    safe_b2 = np.where(b2 > EPS, b2, 1.0)
    factor_nonzero = (gamma - 1.0) * bp / safe_b2 + gamma * p4[..., 0]
    factor = np.where(b2 > EPS, factor_nonzero, p4[..., 0])
    out = np.empty_like(p4)
    out[..., 0] = gamma * (p4[..., 0] + bp)
    out[..., 1:] = p4[..., 1:] + factor[..., None] * beta
    return out


def kallen(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    return x*x + y*y + z*z - 2.0*(x*y + x*z + y*z)


def rambo_massless(n_events: int, n_particles: int, mass: float,
                   rng: np.random.Generator) -> np.ndarray:
    """Uniform massless n-body Lorentz-invariant phase space (RAMBO).

    The auxiliary null vectors are collectively boosted to their CM frame and
    scaled by one common event-wise factor. This is the RAMBO construction, not
    independent final-state generation followed by per-particle adjustment.
    """
    if n_events < 1 or n_particles < 2 or mass <= 0:
        raise ValueError("Require positive event count, >=2 particles and mass")
    r = np.clip(rng.random((n_events, n_particles, 4)), EPS, 1.0 - EPS)
    cos_theta = 2.0*r[..., 0] - 1.0
    sin_theta = np.sqrt(np.maximum(1.0 - cos_theta*cos_theta, 0.0))
    phi = 2.0*np.pi*r[..., 1]
    energy = -np.log(r[..., 2]*r[..., 3])
    q = np.empty((n_events, n_particles, 4), dtype=float)
    q[..., 0] = energy
    q[..., 1] = energy*sin_theta*np.cos(phi)
    q[..., 2] = energy*sin_theta*np.sin(phi)
    q[..., 3] = energy*cos_theta

    total = q.sum(axis=1)
    beta_to_cm = -total[:, 1:] / np.maximum(total[:, :1], EPS)
    q_cm = boost(q, beta_to_cm[:, None, :])
    scale = mass / np.maximum(q_cm[..., 0].sum(axis=1), EPS)
    return q_cm * scale[:, None, None]


def two_body_decay(parents: np.ndarray, m1: np.ndarray | float,
                   m2: np.ndarray | float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Exact isotropic two-body decay for arbitrary parent four-momenta."""
    parents = np.asarray(parents, dtype=float)
    if parents.ndim == 1:
        parents = parents[None, :]
    n = len(parents)
    M = invariant_mass(parents)
    m1 = np.broadcast_to(np.asarray(m1, dtype=float), (n,))
    m2 = np.broadcast_to(np.asarray(m2, dtype=float), (n,))
    if np.any(M + 1e-10 < m1 + m2):
        raise ValueError("Kinematically forbidden two-body decay")
    lam = np.maximum(kallen(M*M, m1*m1, m2*m2), 0.0)
    p_mag = np.sqrt(lam) / np.maximum(2.0*M, EPS)
    e1 = (M*M + m1*m1 - m2*m2) / np.maximum(2.0*M, EPS)
    e2 = (M*M + m2*m2 - m1*m1) / np.maximum(2.0*M, EPS)
    c = 2.0*rng.random(n) - 1.0
    s = np.sqrt(np.maximum(1.0 - c*c, 0.0))
    phi = 2.0*np.pi*rng.random(n)
    vec = np.column_stack((p_mag*s*np.cos(phi), p_mag*s*np.sin(phi), p_mag*c))
    d1 = np.column_stack((e1, vec))
    d2 = np.column_stack((e2, -vec))
    beta = parents[:, 1:] / np.maximum(parents[:, :1], EPS)
    return boost(d1, beta), boost(d2, beta)


def conservation_error(final_p4: np.ndarray, parent_p4: np.ndarray) -> float:
    residual = np.sum(final_p4, axis=-2) - np.asarray(parent_p4)
    return float(np.max(np.abs(residual)))
