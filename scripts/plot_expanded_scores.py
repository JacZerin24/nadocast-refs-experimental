"""Plot engineering-only scores for one held-out case per modeled hazard."""
import argparse,json
from pathlib import Path
import numpy as np

def run(source,out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    hazards=("tor","sig_tor","hail","sig_hail","wind","sig_wind")
    manifest=json.loads((source/"manifest.json").read_text())
    audit=json.loads((source/"audit.json").read_text())
    hold=[r for r in audit if r["split"]=="holdout"]
    out.mkdir(parents=True,exist_ok=True)
    for i,h in enumerate(hazards):
        if manifest["results"][h]["status"]!="engineering_only": continue
        r=max(hold,key=lambda row:row["positive"][i])
        path=source/("scores-"+r["end"][:13].replace(":","")+".npz")
        with np.load(path,allow_pickle=False) as s:
            fig,ax=plt.subplots(figsize=(11,6),layout="constrained")
            points=ax.scatter(s["lon"].ravel(),s["lat"].ravel(),c=s[h].ravel(),s=3,vmin=0,vmax=1,cmap="viridis",linewidths=0)
            ax.set(xlabel="Longitude (degrees)",ylabel="Latitude (degrees)",title=f"{h.upper()} | valid end {r['end']} | F{r['lead']:02d}")
            ax.set_aspect(1.25)
            fig.colorbar(points,ax=ax,label="Uncalibrated classifier score")
            fig.suptitle("ENGINEERING TEST — NOT A FORECAST OR CALIBRATED PROBABILITY",fontsize=11)
            fig.savefig(out/(h+".png"),dpi=150);plt.close(fig)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();run(a.source,a.output)
