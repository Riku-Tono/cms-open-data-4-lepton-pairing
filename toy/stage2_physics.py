"""Stage-2 relativistic broad widths, structured direct decays, and merging."""
from __future__ import annotations
from dataclasses import replace
import numpy as np
from config import DetectorConfig,PhysicsConfig
from detector import apply_detector,pt_eta_phi
from features import PAIRINGS
from generate import sample_parent_p4
from kinematics import boost,invariant_mass,rambo_massless,two_body_decay


def sample_relativistic_spectral_masses(n:int,cfg:PhysicsConfig,rng:np.random.Generator):
    """Sample a fixed-width relativistic Breit-Wigner spectral density in s.

    rho(s) is proportional to 1/((s-m0^2)^2+(m0*Gamma)^2), truncated by
    s>0 and sqrt(s1)+sqrt(s2)<mX. For Gamma comparable to m0 this remains a
    documented toy spectral model, not a complete gauge-invariant propagator.
    """
    ratio=cfg.gamma_y_over_m_y
    if ratio<=0:
        m=np.full(n,cfg.m_y); return m.copy(),m.copy(),{"proposals":n,"accepted":n,"acceptance":1.0,"retained_efficiency":1.0}
    scale=cfg.m_y*(ratio*cfg.m_y); center=cfg.m_y**2
    out=[]; proposals=0; accepted_total=0
    while sum(len(x) for x in out)<n:
        batch=max(2048,3*(n-sum(len(x) for x in out)))
        u=np.clip(rng.random((batch,2)),1e-10,1-1e-10)
        s=center+scale*np.tan(np.pi*(u-.5)); proposals+=batch
        ok=(s[:,0]>0)&(s[:,1]>0)
        masses=np.sqrt(np.maximum(s,0)); ok&=(masses.sum(1)<cfg.m_x)
        accepted_total+=int(np.sum(ok))
        if np.any(ok): out.append(masses[ok])
    accepted=np.concatenate(out,axis=0)[:n]
    return accepted[:,0],accepted[:,1],{"proposals":proposals,"accepted":accepted_total,
        "acceptance":float(accepted_total/proposals),"retained_efficiency":float(n/proposals)}


def generate_sequential_relativistic(n:int,cfg:PhysicsConfig,rng:np.random.Generator)->dict:
    parent=sample_parent_p4(n,cfg,rng); m1,m2,diag=sample_relativistic_spectral_masses(n,cfg,rng)
    y1,y2=two_body_decay(parent,m1,m2,rng); p1,p2=two_body_decay(y1,0.,0.,rng); p3,p4=two_body_decay(y2,0.,0.,rng)
    return {"p4":np.stack((p1,p2,p3,p4),axis=1),"parent_p4":parent,
            "truth_group":np.tile([0,0,1,1],(n,1)),"intermediate_masses":np.column_stack((m1,m2)),
            "hypothesis":np.ones(n,dtype=np.int8),"width_sampling":diag}


def _structured_weight(p4:np.ndarray,m_y:float,sigma:float,strength:float)->np.ndarray:
    scores=np.zeros(len(p4))
    for (a,b),(c,d) in PAIRINGS:
        m1=invariant_mass(p4[:,a]+p4[:,b]); m2=invariant_mass(p4[:,c]+p4[:,d])
        scores+=np.exp(-0.5*((m1-m_y)**2+(m2-m_y)**2)/max(sigma*sigma,1e-12))
    return 1.0+strength*scores


def generate_structured_direct(n:int,cfg:PhysicsConfig,rng:np.random.Generator,
                               strength:float=8.0,sigma_over_my:float=.35)->dict:
    """Permutation-symmetric smooth matrix-element weighting of RAMBO.

    The unnormalised |M|^2 is 1+k*sum_pairings exp(-((mab-mY)^2+
    (mcd-mY)^2)/(2 sigma^2)). Rejection uses the analytic bound 1+3k.
    """
    sigma=max(sigma_over_my*cfg.m_y,1e-6); chunks=[]; proposals=0; accepted_total=0
    while sum(len(x) for x in chunks)<n:
        need=n-sum(len(x) for x in chunks); batch=max(1024,2*need)
        q=rambo_massless(batch,4,cfg.m_x,rng); w=_structured_weight(q,cfg.m_y,sigma,strength)
        accept=rng.random(batch)<w/(1+3*strength); proposals+=batch; accepted_total+=int(np.sum(accept))
        if np.any(accept): chunks.append(q[accept])
    rest=np.concatenate(chunks,axis=0)[:n]; parent=sample_parent_p4(n,cfg,rng)
    final=boost(rest,(parent[:,1:]/parent[:,:1])[:,None,:])
    return {"p4":final,"parent_p4":parent,"truth_group":np.tile([0,0,1,1],(n,1)),
            "intermediate_masses":np.full((n,2),np.nan),"hypothesis":np.zeros(n,dtype=np.int8),
            "structured_sampling":{"proposals":proposals,"accepted":accepted_total,
                                   "acceptance":float(accepted_total/proposals),"retained_efficiency":float(n/proposals),
                                   "strength":strength,"sigma_gev":sigma}}


def merge_particles(p4:np.ndarray,observed:np.ndarray,r_merge:float):
    """Iteratively merge the closest observed pair with DeltaR<R using p4 sum."""
    out=np.asarray(p4,float).copy(); mask=np.asarray(observed,bool).copy(); counts=np.ones(mask.shape,dtype=np.int8); counts[~mask]=0
    if r_merge<=0: return out,mask,counts
    for e in range(len(out)):
        while True:
            active=np.flatnonzero(mask[e])
            if len(active)<2: break
            _,eta,phi=pt_eta_phi(out[e,active]); best=None
            for x in range(len(active)):
                for z in range(x+1,len(active)):
                    dphi=abs((phi[x]-phi[z]+np.pi)%(2*np.pi)-np.pi); dr=float(np.hypot(eta[x]-eta[z],dphi))
                    if best is None or dr<best[0]: best=(dr,active[x],active[z])
            if best is None or best[0]>=r_merge: break
            _,i,j=best; out[e,i]+=out[e,j]; out[e,j]=0.; counts[e,i]+=counts[e,j]; counts[e,j]=0; mask[e,j]=False
    return out,mask,counts


def apply_detector_with_merging(p4:np.ndarray,cfg:DetectorConfig,rng:np.random.Generator,r_merge:float):
    """Smear constituents, cluster by DeltaR, then apply object-level selection."""
    smear_cfg=replace(cfg,efficiency_effect=False,missing_effect=False,acceptance_cut=False,pt_cut=False)
    measured,initial=apply_detector(p4,smear_cfg,rng)
    measured,observed,counts=merge_particles(measured,initial,r_merge)
    pt,eta,_=pt_eta_phi(measured); eff_draw=rng.random(observed.shape); miss_draw=rng.random(observed.shape)
    if cfg.efficiency_effect: observed &= eff_draw<cfg.efficiency
    if cfg.missing_effect: observed &= miss_draw>=cfg.missing_rate
    if cfg.acceptance_cut: observed &= np.abs(eta)<cfg.eta_max
    if cfg.pt_cut: observed &= pt>cfg.pt_min
    measured[~observed]=0.; counts[~observed]=0
    return measured,observed,counts
