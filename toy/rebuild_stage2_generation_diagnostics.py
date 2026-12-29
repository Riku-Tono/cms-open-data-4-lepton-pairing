"""Recompute sampling acceptance diagnostics only; no model is trained."""
from __future__ import annotations
import pandas as pd
import numpy as np
from config import PhysicsConfig
from generate import permute_particles
from stage2_analysis import condition_grid
from stage2_config import Stage2Config
from stage2_physics import generate_sequential_relativistic,generate_structured_direct


def main():
    cfg=Stage2Config(); rows=[]
    for s in range(cfg.seeds):
        seed=cfg.base_seed+s
        for k,c in enumerate(condition_grid(False)):
            derived=(seed*1000+k+1)%(2**32-1); rng=np.random.default_rng(derived)
            a=generate_structured_direct(cfg.events_per_class,PhysicsConfig(m_y=500*c.mass_ratio,gamma_y_over_m_y=c.width_ratio),rng,cfg.structured_strength,cfg.structured_sigma_over_my)
            permute_particles(a,rng)
            b=generate_sequential_relativistic(cfg.events_per_class,PhysicsConfig(m_y=500*c.mass_ratio,gamma_y_over_m_y=c.width_ratio),rng)
            rows.append({"seed":seed,"derived_seed":derived,"condition":c.key(),
                "structured_acceptance":a["structured_sampling"]["acceptance"],"structured_retained_efficiency":a["structured_sampling"]["retained_efficiency"],
                "width_acceptance":b["width_sampling"]["acceptance"],"width_retained_efficiency":b["width_sampling"]["retained_efficiency"]})
    pd.DataFrame(rows).to_csv("outputs_stage2/tables/sampling_diagnostics_corrected.csv",index=False)
    print("sampling diagnostics",len(rows))


if __name__=="__main__": main()
