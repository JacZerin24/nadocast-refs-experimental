"""Render explicitly synthetic maps with verified NWS state/county/CWA files."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scripts.nws_boundary_archive import read_archive
from scripts.spc_map import render


def main():
    ap=argparse.ArgumentParser()
    for layer in ("states","counties","cwa"):
        ap.add_argument("--"+layer,required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    a=ap.parse_args()
    states,smeta=read_archive(a.states,"states")
    counties,cmeta=read_archive(a.counties,"counties")
    lix,lmeta=read_archive(a.cwa,"cwa","LIX")
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"boundary-provenance.json").write_text(json.dumps([smeta,cmeta,lmeta],indent=2)+"\n")
    for hazard,target,peak in (("tornado","EF0+",.68),("hail","1.0in+",.68),("wind","50kt+",.96)):
        lon,lat=np.meshgrid(np.linspace(-125,-66,220),np.linspace(24,50,130))
        p=peak*np.exp(-((lon+93)/9)**2-((lat-35)/4)**2)
        p[(lon<-114)&(lat>43)]=np.nan
        cig=np.where(p>=.3,2,np.where(p>=.15,1,0)).astype(float)
        if hazard in ("tornado","wind"):
            cig[p>=.5]=3
        cig[~np.isfinite(p)]=np.nan
        cig[(lon>-86)&(lon<-84)&(p>=.05)]=np.nan
        meta=dict(field_kind="calibrated_probability",units="fraction",radius_statute_miles=25,
                  model_id="synthetic-only",calibration_id="synthetic-only",validation_id="synthetic-only",
                  observation_revision="synthetic-only",grid_id="synthetic-only",hazard=hazard,target=target,
                  issue_utc="2026-01-01T00:00Z",valid_start_utc="2026-01-01T01:00Z",
                  valid_end_utc="2026-01-01T02:00Z",window_kind="hourly",cig_validation_id="synthetic-only")
        fig,ax=plt.subplots(figsize=(12,7))
        render(ax,lon,lat,p,hazard,meta,states,cig)
        fig.suptitle("SYNTHETIC DESIGN TEST — NOT A FORECAST",fontsize=16,fontweight="bold")
        fig.subplots_adjust(bottom=.19,top=.84)
        fig.savefig(a.output/(hazard+"-synthetic-conus.png"),dpi=150)
        plt.close(fig)
        # Verify local geography independently of full national graphics.
        fig,ax=plt.subplots(figsize=(8,6))
        ax.set_title("NWS LIX CWA and county outlines — geometry only")
        for line in counties:
            if np.any((line[:,0]>-92)&(line[:,0]<-87)&(line[:,1]>28)&(line[:,1]<33)):
                ax.plot(*line.T,color="#aaaaaa",linewidth=.4)
        for line in lix:
            ax.plot(*line.T,color="#1a1a1a",linewidth=1.2)
        ax.set(xlim=(-92,-87),ylim=(28.5,32.5),xlabel="Longitude",ylabel="Latitude")
        ax.set_aspect(1.15)
        fig.savefig(a.output/"lix-boundary-check.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    main()
