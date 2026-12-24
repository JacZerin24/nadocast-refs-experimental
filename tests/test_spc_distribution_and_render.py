import io
import unittest
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scripts.spc_distribution import neighborhood_exceedances,event_exceedances
from scripts.spc_map import render


class DistributionRenderTests(unittest.TestCase):
    def test_distributions(self):
        p=neighborhood_exceedances("tornado",[.7,.1,.1,.05,.04,.01])
        np.testing.assert_allclose(list(p.values()),[.3,.2,.1,.05,.01])
        q=event_exceedances("tornado",[.4,.3,.2,.08,.02])
        np.testing.assert_allclose(list(q.values()),[1,.6,.3,.1,.02])
        with self.assertRaises(ValueError):
            event_exceedances("tornado",[.7,.1,.1,.05,.04,.01])
        with self.assertRaises(ValueError):
            neighborhood_exceedances("hail",[.2,.2,.2,.2,.3])

    def test_render(self):
        lon,lat=np.meshgrid(np.linspace(-123,-68,45),np.linspace(25,49,30))
        p=.7*np.exp(-((lon+96)/8)**2-((lat-36)/4)**2)
        p[:4,:5]=np.nan
        cig=np.where(p>=.3,2,np.where(p>=.1,1,0)).astype(float)
        cig[~np.isfinite(p)]=np.nan
        meta=dict(field_kind="calibrated_probability",units="fraction",radius_statute_miles=25,
                  model_id="synthetic-test",calibration_id="synthetic-test",validation_id="synthetic-test",
                  observation_revision="synthetic-test",grid_id="synthetic-test",hazard="tornado",target="EF0+",
                  issue_utc="2026-12-31T18:00Z",valid_start_utc="2027-01-01T00:00Z",
                  valid_end_utc="2027-01-01T01:00Z",window_kind="hourly",cig_validation_id="synthetic-test")
        fig,ax=plt.subplots()
        try:
            render(ax,lon,lat,p,"tornado",meta,[[(-100,30),(-100,45)]],cig)
            fig.suptitle("SYNTHETIC TEST ONLY — NOT A FORECAST")
            out=io.BytesIO()
            fig.savefig(out,format="png")
            self.assertTrue(out.getvalue().startswith(b"\x89PNG"))
            self.assertGreater(len(out.getvalue()),5000)
            self.assertIn("Probability unknown",[t.get_text() for t in ax.get_legend().get_texts()])
            for change in ({"field_kind":"engineering_score"},{"target":"EF2+"},{"hazard":"wind"}):
                with self.assertRaises(ValueError):
                    render(ax,lon,lat,p,"tornado",dict(meta,**change),[],cig)
        finally:
            plt.close(fig)
