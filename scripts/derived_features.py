"""Physical features; caller must verify units, levels and wind orientation."""
import numpy as np

def lapse_rate(t_lower,t_upper,z_lower,z_upper):
    """K/km, temperature in K and height in m."""
    dz=np.asarray(z_upper)-np.asarray(z_lower)
    return np.divide(1000*(np.asarray(t_lower)-np.asarray(t_upper)),dz,out=np.full(dz.shape,np.nan),where=dz>0)

def bulk_shear(u_lower,v_lower,u_upper,v_upper):
    """Magnitude in m/s for winds in m/s."""
    return np.hypot(np.asarray(u_upper)-u_lower,np.asarray(v_upper)-v_lower)

def mixing_ratio(dewpoint_k,pressure_hpa):
    """Water vapor mixing ratio in g/kg; liquid-water approximation."""
    t=np.asarray(dewpoint_k)-273.15
    e=6.112*np.exp(17.67*t/(t+243.5))
    p=np.asarray(pressure_hpa)
    return np.where(p>e,622*e/(p-e),np.nan)

def gradient(field,spacing_m=15000):
    """Projected grid derivatives per meter, WE:SN order."""
    dy,dx=np.gradient(np.asarray(field,dtype=float),spacing_m)
    return dx,dy

def tendency(previous,current,hours):
    if hours<=0: raise ValueError("Positive interval required")
    return (np.asarray(current)-np.asarray(previous))/hours
