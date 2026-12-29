"""Permutation-robust reconstructed observables and pairing algorithms.

Definitions are also documented in README.md. Missing objects are zero-vectors;
their mask is used explicitly, so no fake on-shell momentum is imputed.
"""
from __future__ import annotations
import itertools
import numpy as np
from detector import pt_eta_phi
from kinematics import invariant_mass

PAIR_INDICES = ((0,1),(0,2),(0,3),(1,2),(1,3),(2,3))
PAIRINGS = (((0,1),(2,3)), ((0,2),(1,3)), ((0,3),(1,2)))
TRIPLES = tuple(itertools.combinations(range(4), 3))


def delta_phi(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.abs((a-b+np.pi) % (2*np.pi) - np.pi)


def pair_masses(p4: np.ndarray) -> np.ndarray:
    return np.stack([invariant_mass(p4[:, i]+p4[:, j]) for i,j in PAIR_INDICES], axis=1)


def pairing_choices(p4: np.ndarray, assumed_m_y: float) -> dict[str, np.ndarray]:
    masses = np.empty((len(p4), 3, 2))
    for k, ((a,b),(c,d)) in enumerate(PAIRINGS):
        masses[:, k, 0] = invariant_mass(p4[:, a]+p4[:, b])
        masses[:, k, 1] = invariant_mass(p4[:, c]+p4[:, d])
    min_difference = np.argmin(np.abs(masses[..., 0]-masses[..., 1]), axis=1)
    min_target = np.argmin(np.sum((masses-assumed_m_y)**2, axis=2), axis=1)
    return {"masses": masses, "min_difference": min_difference, "min_target": min_target}


def truth_pairing_index(groups: np.ndarray) -> np.ndarray:
    out = np.full(len(groups), -1, dtype=int)
    for k, ((a,b),(c,d)) in enumerate(PAIRINGS):
        ok = (groups[:,a] == groups[:,b]) & (groups[:,c] == groups[:,d]) & (groups[:,a] != groups[:,c])
        out[ok] = k
    return out


def _event_shapes(p4: np.ndarray, observed: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(p4); thrust = np.zeros(n); sphericity = np.zeros(n); aplanarity = np.zeros(n)
    for e in range(n):
        v = p4[e, observed[e], 1:]
        norms = np.linalg.norm(v, axis=1)
        denom = norms.sum()
        if len(v) == 0 or denom <= 1e-12:
            continue
        # For N<=4, enumerate sign sums; a thrust maximum lies along one.
        candidates = []
        for signs in itertools.product((-1.0, 1.0), repeat=len(v)):
            axis = np.sum(np.asarray(signs)[:,None]*v, axis=0)
            norm = np.linalg.norm(axis)
            if norm > 1e-12: candidates.append(axis/norm)
        thrust[e] = max(np.sum(np.abs(v@axis))/denom for axis in candidates)
        tensor = np.einsum("ni,nj->ij", v, v) / max(np.sum(v*v), 1e-12)
        eig = np.sort(np.linalg.eigvalsh(tensor))[::-1]
        sphericity[e] = 1.5*(eig[1]+eig[2])
        aplanarity[e] = 1.5*eig[2]
    return thrust, sphericity, aplanarity


def build_features(p4: np.ndarray, observed: np.ndarray, assumed_m_y: float) -> tuple[np.ndarray, list[str]]:
    """Return dense feature matrix; truth history is intentionally unavailable."""
    n = len(p4); cols: list[np.ndarray] = []; names: list[str] = []
    def add(name: str, values: np.ndarray): names.append(name); cols.append(np.asarray(values))
    add("n_observed", observed.sum(1))
    add("m4", invariant_mass(p4.sum(1)))
    pm = pair_masses(p4); pms = np.sort(pm, axis=1)
    for k in range(6): add(f"pair_m_raw_{k}", pm[:,k])
    for k in range(6): add(f"pair_m_sorted_{k}", pms[:,k])
    tm = np.sort(np.stack([invariant_mass(p4[:,list(t)].sum(1)) for t in TRIPLES], axis=1), axis=1)
    for k in range(4): add(f"triple_m_sorted_{k}", tm[:,k])
    pt, eta, phi = pt_eta_phi(p4)
    pts = np.sort(pt, axis=1)[:,::-1]; energies = np.sort(p4[...,0], axis=1)[:,::-1]
    for k in range(4): add(f"pt_sorted_{k}", pts[:,k])
    for k in range(4): add(f"energy_sorted_{k}", energies[:,k])
    # Ranks correspond to the randomized observed slots, never generator order.
    ranks = np.argsort(np.argsort(-p4[...,0], axis=1), axis=1) + 1
    for k in range(4): add(f"energy_rank_random_slot_{k}", ranks[:,k])
    angles=[]; detas=[]; dphis=[]
    direction = p4[...,1:] / np.maximum(np.linalg.norm(p4[...,1:], axis=-1)[...,None], 1e-12)
    for i,j in PAIR_INDICES:
        angles.append(np.arccos(np.clip(np.sum(direction[:,i]*direction[:,j], axis=1), -1, 1)))
        detas.append(np.abs(eta[:,i]-eta[:,j])); dphis.append(delta_phi(phi[:,i],phi[:,j]))
    for prefix, values in (("opening",angles),("deta",detas),("dphi",dphis)):
        arr=np.sort(np.stack(values,axis=1),axis=1)
        for k in range(6): add(f"{prefix}_sorted_{k}",arr[:,k])
    add("pair_m_min",pms[:,0]); add("pair_m_max",pms[:,-1])
    diffs=np.abs(pm[:,:,None]-pm[:,None,:]); diffs[:,np.arange(6),np.arange(6)]=np.inf
    flat=np.argmin(diffs.reshape(n,-1),axis=1); ia,ib=flat//6,flat%6
    closest=np.sort(np.column_stack((pm[np.arange(n),ia],pm[np.arange(n),ib])),axis=1)
    add("closest_pair_mass_low",closest[:,0]); add("closest_pair_mass_high",closest[:,1])
    add("closest_pair_mass_difference",closest[:,1]-closest[:,0])
    choices=pairing_choices(p4,assumed_m_y); rows=np.arange(n)
    md=choices["masses"][rows,choices["min_difference"]]
    mt=choices["masses"][rows,choices["min_target"]]
    add("equal_pair_mass_1",np.min(md,axis=1)); add("equal_pair_mass_2",np.max(md,axis=1))
    add("equal_pair_mass_difference",np.abs(md[:,0]-md[:,1]))
    add("target_pair_chi2",np.sum((mt-assumed_m_y)**2,axis=1))
    # All three pairings as features, sorted within and across pairings.
    allp=np.sort(choices["masses"],axis=2); order=np.argsort(allp.mean(2),axis=1)
    allp=np.take_along_axis(allp,order[:,:,None],axis=1)
    for q in range(3):
        add(f"all_pairing_{q}_low",allp[:,q,0]); add(f"all_pairing_{q}_high",allp[:,q,1])
    thrust,sphericity,aplanarity=_event_shapes(p4,observed)
    add("thrust",thrust); add("sphericity",sphericity); add("aplanarity",aplanarity)
    X=np.column_stack(cols).astype(np.float64)
    X[~np.isfinite(X)]=0.0
    return X,names


def feature_groups(names: list[str]) -> dict[str, list[int]]:
    def idx(pred): return [i for i,n in enumerate(names) if pred(n)]
    masses=idx(lambda n:"pair_m" in n or "pairing" in n or n.startswith("equal_") or n=="target_pair_chi2")
    angles=idx(lambda n:n.startswith(("opening","deta","dphi")))
    shapes=idx(lambda n:n in ("thrust","sphericity","aplanarity"))
    momentum=idx(lambda n:n.startswith(("pt_","energy_")) or n in ("m4","n_observed"))
    no_target=idx(lambda n:"target" not in n)
    return {"pair_masses_only":masses,"angles_only":angles,"event_shapes_only":shapes,
            "momentum_only":momentum,"all_features":list(range(len(names))),"without_assumed_mY":no_target}
