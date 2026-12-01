"""P26 reference values, computed independently of the code that P26 asks Claude to write.

Run from the BeneSim folder:   .venv\\Scripts\\python.exe kit_assets\\p26\\p26_reference.py
It prints the reference values quoted in prompts/P26.txt and writes
kit_assets/p26/design_grid_check.csv, which must match design_grid_reference.csv.

Sources of the equations written here (not taken from BeneSim):
- Plitt (1976) pressure drop, original units (Q in L/min, lengths in cm, Cv in % by volume):
    dP [kPa] = 1.88 Q^1.78 exp(0.0055 Cv) / (Dc^0.37 Di^0.94 h^0.28 (Du^2 + Do^2)^0.87)
  L.R. Plitt, A mathematical model of the hydrocyclone classifier, CIM Bulletin 69(776), 1976,
  as given on the SysCAD help page "Cyclone" (Plitt pressure drop). Head H = dP/(rho_pulp g), g 9.81.
- Covariance of reconciled flows: V^ = V - V A^T (A V A^T)^-1 A V (least-squares reconciliation).
BeneSim's own engine (flowsheet solver, sump, Plitt cyclone, ball mill) solves the circuits.
"""
import csv
import math
import sys
import warnings
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402

from models.cyclone import cyclone_plitt  # noqa: E402
from models.flowsheet import Flowsheet, sump  # noqa: E402
from models.mill import ball_mill  # noqa: E402
from models.sizes import SizeGrid  # noqa: E402
from models.stream import Stream  # noqa: E402
from models.templates import GRINDING_DEFAULTS, GRINDING_FEED_PASSING, GRINDING_MESHES_UM, merged  # noqa: E402

OUT = Path(__file__).with_name("design_grid_check.csv")


def plitt_dp_kpa(q_m3_h, phi, Dc, Di, Do, Du, h, kP=1.0):
    """Plitt pressure drop in kPa; q per cyclone in m3/h, phi feed solids volume fraction, sizes in m."""
    q_lpm = q_m3_h * 1000.0 / 60.0
    cm = 100.0
    return kP * 1.88 * q_lpm**1.78 * math.exp(0.0055 * 100.0 * phi) / (
        (Dc * cm) ** 0.37 * (Di * cm) ** 0.94 * (h * cm) ** 0.28 * ((Du * cm) ** 2 + (Do * cm) ** 2) ** 0.87)


def head_m(feed, c, kP=1.0):
    q = feed.volume_flow_m3_h / c["n_cyclones"]
    phi = feed.solids_volume_m3_h / feed.volume_flow_m3_h
    return plitt_dp_kpa(q, phi, c["Dc"], c["Di"], c["Do"], c["Du"], c["h"], kP) / (feed.pulp_density_t_m3 * 9.81)


def circuit(cyc=None, sump_pct=66.9, fresh_tph=163.2, kP=None):
    """Grinding circuit of models/templates.py; kP None = fixed head (King), else head from flow."""
    s = merged(GRINDING_DEFAULTS, {"cyclones": cyc or {}, "sump": {"target_percent_solids": sump_pct}})
    c = s["cyclones"]

    def cyclones(feed, **kw):
        if kP is not None:
            kw["head_m"] = head_m(feed, kw, kP)
        return cyclone_plitt(feed, **kw)

    fresh = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, fresh_tph, 80.0, 3.5)
    p = Flowsheet()
    p.add_unit("sump", sump, s["sump"])
    p.add_unit("cyclones", cyclones, c, ("underflow", "overflow"))
    p.add_unit("ball mill", ball_mill, s["ball mill"], ("discharge",))
    p.add_feed("fresh feed", fresh, "sump")
    p.connect("cyclones", "underflow", "ball mill", "cyclone underflow")
    p.connect("ball mill", "discharge", "sump", "mill discharge")
    p.connect("sump", "product", "cyclones", "cyclone feed")
    p.add_product("cyclone overflow", "cyclones", "overflow")
    r = p.solve(max_passes=2000)
    st = r.streams
    uf, of, cf = st["cyclone underflow"], st["cyclone overflow"], st["cyclone feed"]
    return {"cl_pct": 100 * uf.solids_tph / fresh_tph, "uf_pct_mass": uf.percent_solids,
            "uf_pct_vol": 100 * uf.solids_volume_m3_h / uf.volume_flow_m3_h, "p80_um": of.d80,
            "water_added_tph": r.water_added_tph, "of_pct_mass": of.percent_solids,
            "q_per_cyclone_m3_h": cf.volume_flow_m3_h / c["n_cyclones"],
            "head_m": head_m(cf, c, kP) if kP is not None else c["head_m"],
            "plitt_head_m": head_m(cf, c, 1.0), "passes": r.passes}


def reconcile(x, sig, A):
    x, sig, A = (np.array(a, float) for a in (x, sig, A))
    V = np.diag(sig**2)
    M = A @ V @ A.T
    xr = x - V @ A.T @ np.linalg.solve(M, A @ x)
    Vh = V - V @ A.T @ np.linalg.solve(M, A @ V)
    return xr, np.sqrt(np.diag(Vh))


def main():
    print("1) Plitt pressure equation")
    k_si = 1.88 * 60000**1.78 / (100**0.37 * 100**0.94 * 100**0.28 * (1e4) ** 0.87)
    print(f"   SI constant (Q m3/s, sizes m, exp(0.55 phi)): {k_si:.2f} kPa")
    F, x, rho = 417.96, 0.669, 3.5
    vs, vw = F / rho, F * (1 - x) / x
    q, phi = (vs + vw) / 3, vs / (vs + vw)
    rho_p = 1 / (x / rho + (1 - x))
    dp = plitt_dp_kpa(q, phi, 0.38, 0.100, 0.152, 0.076, 1.281)
    print(f"   Example 10.2 feed: Q/cyclone {q:.2f} m3/h, phi {phi:.4f}, dP {dp:.2f} kPa, "
          f"pulp {rho_p:.4f} t/m3, H {dp / (rho_p * 9.81):.3f} m, kP for 3.81 m = {3.81 / (dp / (rho_p * 9.81)):.4f}")
    print("2) Reconciled flows and their standard deviations")
    for x_, s_, A_ in (([100, 61, 41], [2, 1, 1], [[1, -1, -1]]),
                       ([160, 395, 560, 380, 166], [3.2, 7.9, 11.2, 7.6, 3.32],
                        [[1, 1, -1, 0, 0], [0, 0, 1, -1, -1], [0, -1, 0, 1, 0]])):
        xr, sd = reconcile(x_, s_, A_)
        print("   reconciled", np.round(xr, 3), " sd", np.round(sd, 4))
    print("3) Grinding circuit and design grid")
    for label, kw in (("default, fixed head", {}), ("default, head from flow kP 1", {"kP": 1.0})):
        r = circuit(**kw)
        print(f"   {label}: " + ", ".join(f"{k} {v:.4g}" for k, v in r.items()))
    for du in (0.060, 0.085, 0.090, 0.100):
        r = circuit({"Du": du})
        print(f"   fixed head, Du {du * 1000:.0f} mm: CL {r['cl_pct']:.1f} %, UF {r['uf_pct_vol']:.2f} % by volume")
    rows = []
    for mode, kP in (("fixed", None), ("from_flow", 1.0)):
        for n in (3, 4, 5, 6):
            for du in (76, 85, 90, 95, 100):
                for sp in (60.0, 62.0, 64.0, 66.9):
                    r = circuit({"Du": du / 1000, "n_cyclones": n}, sp, kP=kP)
                    rows.append({"head_mode": mode, "n_cyclones": n, "Du_mm": du, "sump_pct_solids": sp,
                                 **{k: round(v, 3) for k, v in r.items()}})
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"   wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
