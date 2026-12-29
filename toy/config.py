"""Configuration dataclasses and scan grids."""
from __future__ import annotations
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class PhysicsConfig:
    m_x: float = 500.0
    m_y: float = 150.0
    gamma_y_over_m_y: float = 0.0
    parent_pt_scale: float = 0.0
    parent_rapidity_sigma: float = 0.0


@dataclass(frozen=True)
class DetectorConfig:
    energy_resolution: bool = True
    angular_resolution: bool = True
    efficiency_effect: bool = True
    missing_effect: bool = True
    acceptance_cut: bool = True
    pt_cut: bool = True
    resolution_a: float = 0.10
    resolution_b: float = 0.01
    angular_sigma: float = 0.002
    efficiency: float = 0.98
    missing_rate: float = 0.0
    eta_max: float = 2.5
    pt_min: float = 5.0


@dataclass(frozen=True)
class RunConfig:
    seed: int = 20260802
    events_per_hypothesis: int = 50_000
    physics: PhysicsConfig = PhysicsConfig()
    detector: DetectorConfig = DetectorConfig()


MASS_RATIOS = (0.05, 0.10, 0.20, 0.30, 0.40, 0.48)
RESOLUTION_A = (0.00, 0.05, 0.10, 0.20, 0.30)
MISSING_RATES = (0.00, 0.02, 0.05, 0.10, 0.20)
WIDTH_RATIOS = (0.00, 0.01, 0.05, 0.10, 0.20)


def quick_config(seed: int = 20260802) -> RunConfig:
    return replace(RunConfig(seed=seed), events_per_hypothesis=2_500)
