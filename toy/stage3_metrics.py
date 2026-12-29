"""Event-level matching history observables and classifier-free distances."""
from __future__ import annotations
import numpy as np
from scipy.spatial.distance import jensenshannon
from scipy.stats import wasserstein_distance
from detector import pt_eta_phi
from features import PAIRINGS,pair_masses,truth_pairing_index
from kinematics import invariant_mass


def _softmax_negative(score:np.ndarray,temperature:float=1.0)->np.ndarray:
    z=-score/max(temperature,1e-12); z-=np.max(z,axis=1,keepdims=True); p=np.exp(np.clip(z,-700,0)); return p/np.maximum(p.sum(1,keepdims=True),1e-300)


def _rank_and_summary(score:np.ndarray):
    order=np.argsort(score,axis=1); sorted_score=np.take_along_axis(score,order,axis=1)
    rank=np.argsort(order,axis=1)+1
    return order,rank,sorted_score,sorted_score[:,1]-sorted_score[:,0]


def _delta_r_matrix(p4:np.ndarray)->np.ndarray:
    _,eta,phi=pt_eta_phi(p4); out=np.zeros((len(p4),4,4))
    for i in range(4):
        for j in range(i+1,4):
            dphi=np.abs((phi[:,i]-phi[:,j]+np.pi)%(2*np.pi)-np.pi); out[:,i,j]=out[:,j,i]=np.hypot(eta[:,i]-eta[:,j],dphi)
    return out


def event_matching_audit(p4:np.ndarray,observed:np.ndarray,m_y:float,truth_groups:np.ndarray|None,
                         mass_sigma_fraction:float=.05,difference_temperature:float=.10,width_ratio:float=0.0):
    n=len(p4); masses=np.empty((n,3,2),dtype=float)
    for k,((a,b),(c,d)) in enumerate(PAIRINGS):
        masses[:,k,0]=invariant_mass(p4[:,a]+p4[:,b]); masses[:,k,1]=invariant_mass(p4[:,c]+p4[:,d])
    valid=observed.all(1); sigma=max(np.hypot(mass_sigma_fraction,width_ratio)*m_y,1e-9)
    diff=np.abs(masses[:,:,0]-masses[:,:,1])/max(m_y,1e-9)
    chi2=np.sum(((masses-m_y)/sigma)**2,axis=2)
    od,rd,sd,gapd=_rank_and_summary(diff); oc,rc,sc,gapc=_rank_and_summary(chi2)
    pd=_softmax_negative(diff,difference_temperature); pc=_softmax_negative(chi2,2.0)
    hd=-np.sum(pd*np.log(np.maximum(pd,1e-300)),axis=1); hc=-np.sum(pc*np.log(np.maximum(pc,1e-300)),axis=1)
    rows=np.arange(n); best=oc[:,0]; selected=masses[rows,best]
    pm=pair_masses(p4); result={"valid_four":valid,"matching_masses":masses,"difference_score":diff,"chi2_score":chi2,
        "difference_order":od,"chi2_order":oc,"difference_rank":rd,"chi2_rank":rc,
        "difference_sorted":sd,"chi2_sorted":sc,"difference_best_second_gap":gapd,"chi2_best_second_gap":gapc,
        "difference_probability":pd,"chi2_probability":pc,"difference_entropy":hd,"chi2_entropy":hc,
        "best_pair_mass":selected.mean(1),"pair_mass_difference":np.abs(selected[:,0]-selected[:,1]),
        "minimum_pair_mass":pm.min(1),"maximum_pair_mass":pm.max(1)}
    truth=np.full(n,-1,dtype=np.int8); truth_rank_diff=np.full(n,-1,dtype=np.int8); truth_rank_chi2=np.full(n,-1,dtype=np.int8)
    true_m=np.full((n,2),np.nan); cross_m=np.full((n,4),np.nan); true_dr=np.full((n,2),np.nan); cross_dr=np.full((n,4),np.nan)
    if truth_groups is not None:
        truth=truth_pairing_index(truth_groups).astype(np.int8); good=truth>=0
        truth_rank_diff[good]=rd[rows[good],truth[good]]; truth_rank_chi2[good]=rc[rows[good],truth[good]]
        dr=_delta_r_matrix(p4)
        for e in np.flatnonzero(good):
            true_edges=PAIRINGS[int(truth[e])]; cross_edges=[]
            for i in range(4):
                for j in range(i+1,4):
                    if (i,j) not in true_edges: cross_edges.append((i,j))
            true_m[e]=[invariant_mass(p4[e,i]+p4[e,j]) for i,j in true_edges]
            cross_m[e]=[invariant_mass(p4[e,i]+p4[e,j]) for i,j in cross_edges]
            true_dr[e]=[dr[e,i,j] for i,j in true_edges]; cross_dr[e]=[dr[e,i,j] for i,j in cross_edges]
    result.update({"truth_matching":truth,"truth_rank_difference":truth_rank_diff,"truth_rank_chi2":truth_rank_chi2,
                   "true_pair_masses":true_m,"cross_pair_masses":cross_m,"true_pair_delta_r":true_dr,"cross_pair_delta_r":cross_dr})
    return result


def distribution_distances(a:np.ndarray,b:np.ndarray,bins:int=80):
    a=np.asarray(a,float); b=np.asarray(b,float); a=a[np.isfinite(a)]; b=b[np.isfinite(b)]
    if len(a)==0 or len(b)==0: return {"wasserstein1":np.nan,"js_divergence":np.nan,"overlap_coefficient":np.nan}
    pooled=np.concatenate((a,b)); lo,hi=np.quantile(pooled,[.001,.999])
    if hi<=lo: return {"wasserstein1":0.0,"js_divergence":0.0,"overlap_coefficient":1.0}
    edges=np.linspace(lo,hi,bins+1); ha=np.histogram(np.clip(a,lo,hi),edges)[0].astype(float)+1e-12; hb=np.histogram(np.clip(b,lo,hi),edges)[0].astype(float)+1e-12
    pa=ha/ha.sum(); pb=hb/hb.sum(); js=float(jensenshannon(pa,pb,base=2.0)**2)
    return {"wasserstein1":float(wasserstein_distance(a,b)),"js_divergence":js,"overlap_coefficient":float(np.minimum(pa,pb).sum())}
