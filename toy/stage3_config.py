"""Fixed Stage-3 scope; Stage-1/2 files are not modified by the runner."""
from __future__ import annotations
from dataclasses import dataclass

WIDTHS=(0.0,0.1,0.2,0.3,0.35,0.4,0.45,0.5,0.6)
BOUNDARY_WIDTHS={0.3,0.35,0.4,0.45,0.5}
MODELS=("fixed_width_toy","phase_space_amplitude")
DISTANCE_OBSERVABLES=("best_pair_mass","pair_mass_difference","best_second_gap",
    "matching_entropy","thrust","sphericity","aplanarity","minimum_pair_mass","maximum_pair_mass")


@dataclass(frozen=True)
class Stage3Config:
    base_seed:int=20261001
    events_per_class:int=3000
    outer_seeds:int=10
    boundary_seeds:int=20
    bootstrap_replicates:int=2000
    rf_trees:int=80
    rf_depth:int=14
    mass_sigma_fraction:float=0.05
    difference_temperature:float=0.10


def seed_count(width:float,cfg:Stage3Config)->int:
    return cfg.boundary_seeds if width in BOUNDARY_WIDTHS else cfg.outer_seeds


def quick_stage3_config()->Stage3Config:
    return Stage3Config(events_per_class=500,outer_seeds=2,boundary_seeds=2,
                        bootstrap_replicates=300,rf_trees=40)
