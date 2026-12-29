"""Alternative scalar sequential amplitude model on factorised four-body phase space."""
from __future__ import annotations
import numpy as np
from config import PhysicsConfig
from generate import sample_parent_p4
from kinematics import kallen,two_body_decay
from stage2_physics import sample_relativistic_spectral_masses


def sample_amplitude_masses(n:int,cfg:PhysicsConfig,rng:np.random.Generator):
    """Sample BW(s1) BW(s2) times the parent two-body phase-space factor.

    For scalar constant vertices and massless daughters, the remaining mass
    dependence of factorised dPhi4 is sqrt(lambda(mX^2,s1,s2))/mX^2.
    This is not a coherent identical-particle amplitude and has no crossed
    pairing interference.
    """
    if cfg.gamma_y_over_m_y<=0:
        m=np.full(n,cfg.m_y); return m.copy(),m.copy(),{"proposals":n,"phase_acceptance":1.0}
    chunks=[]; proposed=0; accepted=0
    while sum(len(x) for x in chunks)<n:
        need=n-sum(len(x) for x in chunks); batch=max(1024,2*need)
        m1,m2,_=sample_relativistic_spectral_masses(batch,cfg,rng); proposed+=batch
        lam=np.maximum(kallen(cfg.m_x**2,m1*m1,m2*m2),0.0)
        phase=np.sqrt(lam)/(cfg.m_x**2)
        keep=rng.random(batch)<np.clip(phase,0.0,1.0); accepted+=int(np.sum(keep))
        if np.any(keep): chunks.append(np.column_stack((m1[keep],m2[keep])))
    masses=np.concatenate(chunks,axis=0)[:n]
    return masses[:,0],masses[:,1],{"proposals":proposed,"accepted":accepted,
        "phase_acceptance":float(accepted/proposed),"retained_efficiency":float(n/proposed)}


def generate_sequential_amplitude(n:int,cfg:PhysicsConfig,rng:np.random.Generator)->dict:
    parent=sample_parent_p4(n,cfg,rng); m1,m2,diag=sample_amplitude_masses(n,cfg,rng)
    y1,y2=two_body_decay(parent,m1,m2,rng); p1,p2=two_body_decay(y1,0.,0.,rng); p3,p4=two_body_decay(y2,0.,0.,rng)
    return {"p4":np.stack((p1,p2,p3,p4),axis=1),"parent_p4":parent,
        "truth_group":np.tile([0,0,1,1],(n,1)),"intermediate_masses":np.column_stack((m1,m2)),
        "hypothesis":np.ones(n,dtype=np.int8),"amplitude_sampling":diag}
