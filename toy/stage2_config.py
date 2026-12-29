"""Stage-2 grids. Stage-1 configuration and outputs remain untouched."""
from __future__ import annotations
from dataclasses import dataclass

WIDTH_GRID = (0.0, 0.05, 0.10, 0.20, 0.30, 0.40, 0.60)
MERGE_GRID = (0.0, 0.05, 0.10, 0.20, 0.40)
MASS_GRID = (0.05, 0.10, 0.20, 0.30, 0.40, 0.48)
MIXTURE_GRID = (1e-1, 1e-2, 1e-3, 1e-4)
FPR_GRID = (1e-2, 1e-3, 1e-4)


@dataclass(frozen=True)
class Stage2Config:
    base_seed: int = 20260901
    seeds: int = 5
    events_per_class: int = 5000
    rare_background_events: int = 100_000
    rare_signal_events: int = 50_000
    bootstrap_replicates: int = 2000
    structured_strength: float = 8.0
    structured_sigma_over_my: float = 0.35
    rf_trees: int = 100
    rf_depth: int = 14


def quick_stage2_config() -> Stage2Config:
    return Stage2Config(seeds=2, events_per_class=700, rare_background_events=5000,
                        rare_signal_events=2500, bootstrap_replicates=300, rf_trees=50)
