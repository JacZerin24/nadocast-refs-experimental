"""Compare pooled and lead-specific scores for a single valid hour."""
import argparse,json
from pathlib import Path
import numpy as np

def plot(source,out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from infer_engineering import HAZARDS,lead_group
    report=json.loads((source/"manifest.json").read_text())
    lead=report["lead"];group=lead_group(lead)
    out.mkdir(parents=True,exist_ok=True)
    with np.load(source/"scores.npz",allow_pickle=False) as s:
        for hazard in HAZARDS:
            fig,axes=plt.subplots(1,2,figsize=(14,5),layout="constrained")
            for ax,g in zip(axes,("pooled",group)):
                v=s[f"{g}_{hazard}"]
                im=ax.scatter(s["lon"].ravel(),s["lat"].ravel(),c=v.ravel(),s=2,cmap="viridis",vmin=0,vmax=1,linewidths=0)
                ax.set(title=f"{g} | maximum score {v.max():.3f}",xlabel="Longitude",ylabel="Latitude")
                ax.set_aspect(1.25)
            fig.colorbar(im,ax=axes,label="Uncalibrated classifier score")
            fig.suptitle(f"{hazard.upper()} | {report['init']} F{lead:02d} | valid end {report['valid_end']}\nENGINEERING TEST — NOT A FORECAST OR PROBABILITY",fontsize=11)
            fig.savefig(out/f"{hazard}.png",dpi=140);plt.close(fig)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();plot(a.source,a.output)
