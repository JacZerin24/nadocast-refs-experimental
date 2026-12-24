"""Distribution transforms, not a trained model or an operational CIG mapping."""
import numpy as np
from scripts.spc_product_contract import TARGETS


def checked_pmf(hazard, mass, unit):
    """Ordered mutually exclusive severity bins, with no-event bin only for neighborhood.

    Event conditioning requires qualifying events, deduplicated and separately
    modeled; do not feed a neighborhood maximum distribution as event input.
    """
    if hazard not in ("tornado","hail","wind") or unit not in ("neighborhood_maximum","qualifying_event"):
        raise ValueError("explicit hazard and distribution unit required")
    p=np.asarray(mass,dtype=float)
    n=len(TARGETS[hazard])+(unit=="neighborhood_maximum")
    if p.ndim==0 or p.shape[-1]!=n or not np.all(np.isfinite(p)) or np.any(p<0) or np.any(p>1):
        raise ValueError("invalid severity mass")
    if not np.allclose(p.sum(axis=-1),1,atol=1e-10,rtol=0):
        raise ValueError("severity mass must sum to one")
    return p


def neighborhood_exceedances(hazard, mass):
    """Return nested unconditional exceedances from a maximum-intensity PMF."""
    p=checked_pmf(hazard,mass,"neighborhood_maximum")
    return dict(zip(TARGETS[hazard],np.moveaxis(np.cumsum(p[..., :0:-1],axis=-1)[...,::-1],-1,0)))


def event_exceedances(hazard,mass):
    """Return event-conditional exceedances, not neighborhood probabilities or CIGs."""
    p=checked_pmf(hazard,mass,"qualifying_event")
    return dict(zip(TARGETS[hazard],np.moveaxis(np.cumsum(p[...,::-1],axis=-1)[...,::-1],-1,0)))
