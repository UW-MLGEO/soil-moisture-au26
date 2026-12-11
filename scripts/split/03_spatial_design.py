"""Spatial split design: held-out test regions, edge buffer, and spatial-block CV folds compared across
block designs.

Invocation (from the repository root, after 01_station_attributes.py and 02_autocorrelation.py):
    pixi run python scripts/split/03_spatial_design.py

Prerequisites (read-only):
    output/splits/proposal_2026-12-08/station_attributes.csv   from script 01 (includes TerraClimate tc_*)
    output/reference/cb_2023_us_state_20m.zip                   Census state outlines
Runtime about 2 min.

Outputs (output/splits/proposal_2026-12-08/):
    test_region_candidates.csv          counts for every candidate region considered
    assignment_recommended.csv          station_id, role, fold (+ block, climate, eligibility columns)
    assignment_alternatives.csv         station_id, role and fold under every CV design compared
    cv_buffer_exclusions.csv            fold, station_id: training stations dropped while validating fold
    design_comparison.csv               balance and distance metrics per CV design
    nnd_quantiles.csv                   nearest-training-station distance quantiles (deployment, test, CV)
    summary_by_network.csv, summary_by_layer.csv, summary_by_climate.csv   counts per fold / region
    maps/recommended_folds.png, maps/test_regions.png, maps/cv_designs.png, maps/nnd_ecdf.png

Definitions
- Climate (TerraClimate 1991-2020): aridity AI = P/PET split at 0.5 (UNEP semi-arid / dry sub-humid
  boundary) into dry / moist, and mean annual temperature split at 7 and 15 degC into cold / temperate
  / warm, giving six climate groups. PBO_H2O/POINT-LOMA (ocean cell) takes its nearest station's values.
- Co-located stations: stations within COLOC_KM (12.5 km, one NLDAS cell; > one 9 km L4 cell) are
  linked by single linkage; each linked group is one assignment unit so stations that may share a
  product cell never sit in different folds.
- Test regions are state sets (Census 2023 outlines; a station takes the state it falls in, or the
  nearest one if just offshore). Every non-region station within BUFFER_KM of any test-region station
  is role buffer_excluded and used nowhere.
- CV designs (on train_cv stations only): regular square blocks in EPSG:5070 of side 100/200/300/400
  km (origin x0, y0 fixed; grid300 also with the origin shifted 150 km in x and y), and k-means blocks
  on projected coordinates (K = 15, 30, 60; seed fixed).
  Blocks are assigned to N_FOLDS folds by greedy-plus-local-search minimization of squared relative
  deviation from equal shares of: stations (weight 3), surface-data-eligible (2), root-zone-data-
  eligible (2), Noah-metric stations (1), SNOTEL stations (1), and each of the six climate groups (1);
  best of N_RESTARTS (100) seeded restarts.
- CV buffer: while validating fold k, training stations within BUFFER_KM of any fold-k station are
  dropped (cv_buffer_exclusions.csv); they stay in training for the other folds.
- Nearest-neighbour distance (NND, Mila et al. 2022): for CV, each validation station's distance to the
  nearest station in the training folds (after the buffer); for the test regions, each test station's
  distance to the nearest train_cv station; for deployment, distance from a 25 km grid over CONUS land
  to the nearest of the 1,210 stations. A CV design whose NND distribution sits between deployment and
  test mimics the extrapolation the model will face.
"""

from pathlib import Path
import sys

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial import cKDTree
from shapely.geometry import MultiPoint
from sklearn.cluster import KMeans

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from sm_drydown.utils.maps import conus_states, station_xy, INK, INK2, MUTED, OUTLINE, SURFACE  # noqa: E402

OUT = REPO / "output/splits/proposal_2026-12-08"
STATES = REPO / "output/reference/cb_2023_us_state_20m.zip"
SEED = 20261208
N_FOLDS, N_RESTARTS = 5, 100
BUFFER_KM, COLOC_KM = 50.0, 12.5
X0, Y0 = -2_400_000.0, 200_000.0          # grid origin, EPSG:5070 [m]
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
GREY = "#c3c2b7"

CANDIDATES = {
    "southwest_AZ_NM": ["AZ", "NM"],
    "southwest_AZ": ["AZ"],
    "southwest_NM": ["NM"],
    "southeast_AL_GA_FL_SC": ["AL", "GA", "FL", "SC"],
    "southeast_AL_MS_GA_FL_SC_TN": ["AL", "MS", "GA", "FL", "SC", "TN"],
    "southeast_AL_MS": ["AL", "MS"],
    "north_MT_ND_SD_MN": ["MT", "ND", "SD", "MN"],
    "north_MT_WY_ND_SD": ["MT", "WY", "ND", "SD"],
    "north_ND_SD_NE_MN_IA": ["ND", "SD", "NE", "MN", "IA"],
    "northwest_WA_OR": ["WA", "OR"],
    "northrockies_ID_MT": ["ID", "MT"],
}
RECOMMENDED = {"southwest": "southwest_AZ_NM", "southeast": "southeast_AL_GA_FL_SC", "north": "north_MT_ND_SD_MN"}
DESIGNS = {"grid100": ("grid", 100), "grid200": ("grid", 200), "grid300": ("grid", 300), "grid400": ("grid", 400),
           "grid300_shifted": ("grid", 300), "kmeans15": ("kmeans", 15), "kmeans30": ("kmeans", 30),
           "kmeans60": ("kmeans", 60)}
SHIFT_KM = {"grid300_shifted": 150}       # origin moved by this much in x and y (sensitivity to grid placement)
RECOMMENDED_DESIGN = "grid300"
CLIMATE_GROUPS = ["dry_cold", "dry_temperate", "dry_warm", "moist_cold", "moist_temperate", "moist_warm"]


def load() -> gpd.GeoDataFrame:
    a = pd.read_csv(OUT / "station_attributes.csv")
    a = a.merge(station_xy(a), on="station_id")
    for c in ["tc_ai", "tc_tmean_c", "tc_pr_mm_yr", "tc_pet_mm_yr", "tc_pr_seasonality"]:
        miss = a[c].isna()
        if miss.any():
            ok = a[~miss]
            _, j = cKDTree(ok[["x", "y"]]).query(a.loc[miss, ["x", "y"]])
            a.loc[miss, c] = ok[c].to_numpy()[j]
    dry = np.where(a.tc_ai < 0.5, "dry", "moist")
    temp = np.select([a.tc_tmean_c < 7, a.tc_tmean_c < 15], ["cold", "temperate"], "warm")
    a["climate_group"] = pd.Series(dry) + "_" + pd.Series(temp)
    a["aridity_class"] = pd.cut(a.tc_ai, [0, 0.2, 0.5, 0.65, 100], labels=["arid", "semi-arid", "dry sub-humid", "humid"])
    g = gpd.GeoDataFrame(a, geometry=gpd.points_from_xy(a.x, a.y), crs="EPSG:5070")
    states = conus_states(STATES)[["STUSPS", "geometry"]]
    g = gpd.sjoin_nearest(g, states, how="left").drop(columns="index_right")
    g = g[~g.index.duplicated()]
    Z = linkage(g[["x", "y"]].to_numpy(), method="single")
    g["coloc_group"] = fcluster(Z, COLOC_KM * 1000, criterion="distance")
    return g


def counts(df: pd.DataFrame) -> dict:
    return {"stations": len(df), "surface_eligible": int(df.surface_eligible.sum()),
            "surface_data_eligible": int(df.surface_data_eligible.sum()),
            "rootzone_eligible": int(df.rootzone_eligible.sum()),
            "rootzone_data_eligible": int(df.rootzone_data_eligible.sum()),
            "nldas_flag": int(df.nldas.sum()), "noah_metrics": int(df.has_metrics_noah.sum()),
            "old_windows_surface": int(df.old_windows_surface.sum()),
            "old_windows_rootzone": int(df.old_windows_rootzone.sum())}


def net_mix(df: pd.DataFrame) -> str:
    vc = df.network.value_counts()
    return "; ".join(f"{k} {v}" for k, v in vc.items())


def candidate_table(g: gpd.GeoDataFrame) -> pd.DataFrame:
    rows = []
    for name, sts in CANDIDATES.items():
        r = g[g.STUSPS.isin(sts)]
        vc = r.network.value_counts()
        d = cKDTree(r[["x", "y"]]).query(g.loc[~g.STUSPS.isin(sts), ["x", "y"]])[0] / 1000
        cg = r.climate_group.value_counts()
        rows.append({"candidate": name, "states": "+".join(sts), **counts(r),
                     "top_network": vc.index[0], "top_network_share": round(vc.iloc[0] / len(r), 2),
                     "n_networks": len(vc), "network_mix": net_mix(r),
                     "median_tc_ai": round(r.tc_ai.median(), 2), "median_tc_tmean_c": round(r.tc_tmean_c.median(), 1),
                     "main_climate_group": cg.index[0], "main_climate_share": round(cg.iloc[0] / len(r), 2),
                     "buffer_stations": int((d < BUFFER_KM).sum()),
                     "train_left_in_main_climate": int(((g.climate_group == cg.index[0]) & ~g.STUSPS.isin(sts)).sum())})
    return pd.DataFrame(rows)


def block_ids(t: pd.DataFrame, kind: str, param: int, shift_km: float = 0.0) -> pd.Series:
    """Block label per coloc_group (using the group's centroid), mapped back to stations."""
    cen = t.groupby("coloc_group")[["x", "y"]].mean()
    if kind == "grid":
        s, x0, y0 = param * 1000.0, X0 - shift_km * 1000, Y0 - shift_km * 1000
        lab = ((cen.x - x0) // s).astype(int).astype(str) + "_" + ((cen.y - y0) // s).astype(int).astype(str)
    else:
        w = t.groupby("coloc_group").size()
        km = KMeans(n_clusters=param, random_state=SEED, n_init=20).fit(cen.to_numpy(), sample_weight=w.to_numpy())
        lab = pd.Series(km.labels_.astype(str), index=cen.index)
    return t.coloc_group.map(lab)


def features(t: pd.DataFrame, blocks: pd.Series):
    F = pd.DataFrame({"stations": 1, "surface": t.surface_data_eligible.astype(int),
                      "rootzone": t.rootzone_data_eligible.astype(int), "noah": t.has_metrics_noah.astype(int),
                      "snotel": (t.network == "SNOTEL").astype(int)}, index=t.index)
    F = F.join(pd.get_dummies(t.climate_group).reindex(columns=CLIMATE_GROUPS, fill_value=0).astype(int))
    W = np.array([3, 2, 2, 1, 1] + [1] * len(CLIMATE_GROUPS), float)
    return F.groupby(blocks.to_numpy()).sum(), W


def assign_folds(Fb: pd.DataFrame, W: np.ndarray, rng) -> pd.Series:
    """Fold (0..N_FOLDS-1) per block: greedy fill in size order (randomly perturbed after restart 0), then
    local search with single-block moves and pairwise swaps until no improvement; best restart kept."""
    X = Fb.to_numpy(float)
    n = len(X)
    target = X.sum(0) / N_FOLDS
    scale = W / np.maximum(target, 1) ** 2

    def cost(S):                     # S: (..., m) -> (...)
        return (((S - target) ** 2) * scale).sum(-1)

    best, best_c = None, np.inf
    for r in range(N_RESTARTS):
        size = X[:, 0] * (1 if r == 0 else rng.uniform(0.7, 1.3, n))
        order = np.argsort(-size, kind="stable")
        lab = np.full(n, -1)
        S = np.zeros((N_FOLDS, X.shape[1]))
        for i in order:
            k = int(np.argmin(cost(S + X[i]) - cost(S)))
            lab[i] = k
            S[k] += X[i]
        improved = True
        while improved:
            improved = False
            for i in rng.permutation(n):
                a = lab[i]
                gain = cost(S[a] - X[i]) - cost(S[a]) + cost(S + X[i]) - cost(S)
                gain[a] = 0
                b = int(np.argmin(gain))
                if gain[b] < -1e-12:
                    S[a] -= X[i]; S[b] += X[i]; lab[i] = b; improved = True
            for i in rng.permutation(n):
                a = lab[i]
                bj = lab
                d = X - X[i]                                   # moving j into a, i out of a
                delta = (cost(S[a] + d) - cost(S[a]) + cost(S[bj] - d) - cost(S[bj]))
                delta[bj == a] = 0
                j = int(np.argmin(delta))
                if delta[j] < -1e-12:
                    b = lab[j]
                    S[a] += X[j] - X[i]; S[b] += X[i] - X[j]; lab[i], lab[j] = b, a; improved = True
        c = float(cost(S).sum())
        if c < best_c:
            best, best_c = lab.copy(), c
    return pd.Series(best, index=Fb.index)


def cv_buffer(t: pd.DataFrame, fold: pd.Series):
    """Per fold: training stations within BUFFER_KM of any validation station; and validation NNDs."""
    excl, nnd = [], []
    P = t[["x", "y"]].to_numpy()
    for k in sorted(fold.unique()):
        v = (fold == k).to_numpy()
        dv = cKDTree(P[v]).query(P[~v])[0] / 1000
        drop = dv < BUFFER_KM
        tr_idx = np.where(~v)[0]
        excl += [(k, sid) for sid in t.station_id.to_numpy()[tr_idx[drop]]]
        keep = tr_idx[~drop]
        nnd.append(cKDTree(P[keep]).query(P[v])[0] / 1000)
    return pd.DataFrame(excl, columns=["fold", "station_id"]), np.concatenate(nnd)


def deployment_nnd(states: gpd.GeoDataFrame, g: gpd.GeoDataFrame) -> np.ndarray:
    xmin, ymin, xmax, ymax = states.total_bounds
    xs, ys = np.meshgrid(np.arange(xmin, xmax, 25_000), np.arange(ymin, ymax, 25_000))
    pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(xs.ravel(), ys.ravel()), crs=states.crs)
    pts = gpd.sjoin(pts, states[["geometry"]], predicate="within").drop_duplicates("geometry")
    return cKDTree(g[["x", "y"]].to_numpy()).query(np.column_stack([pts.geometry.x, pts.geometry.y]))[0] / 1000


def q(a):
    return {f"nnd_p{p}_km": round(float(np.percentile(a, p)), 1) for p in [10, 25, 50, 75, 90]}


def summary(df: pd.DataFrame, by: str, col: str) -> pd.DataFrame:
    t = pd.crosstab(df[by], df[col], margins=True, margins_name="total")
    return t


def main():
    rng = np.random.default_rng(SEED)
    g = load()
    states = conus_states(STATES)
    print(f"stations {len(g)}; co-located groups {g.coloc_group.nunique()} "
          f"(largest {g.coloc_group.value_counts().iloc[0]} stations)")

    cand = candidate_table(g)
    cand.to_csv(OUT / "test_region_candidates.csv", index=False)
    print(cand.drop(columns=["network_mix"]).to_string())

    # Test regions and buffer.
    g["role"] = "train_cv"
    for name, key in RECOMMENDED.items():
        g.loc[g.STUSPS.isin(CANDIDATES[key]), "role"] = f"test_region_{name}"
    test = g.role.str.startswith("test_region")
    # Co-located groups straddling a region edge go wholly to the region.
    tg = set(g.loc[test, "coloc_group"])
    for grp in tg:
        m = (g.coloc_group == grp) & ~test
        if m.any():
            g.loc[m, "role"] = g.loc[(g.coloc_group == grp) & test, "role"].iloc[0]
    test = g.role.str.startswith("test_region")
    d = cKDTree(g.loc[test, ["x", "y"]]).query(g.loc[~test, ["x", "y"]])[0] / 1000
    g.loc[g.index[~test][d < BUFFER_KM], "role"] = "buffer_excluded"
    train = g[g.role == "train_cv"].copy()
    test_nnd = cKDTree(train[["x", "y"]]).query(g.loc[test, ["x", "y"]])[0] / 1000
    print(g.role.value_counts())

    dep_nnd = deployment_nnd(states, g)
    nnd_rows = [{"set": "deployment (CONUS 25 km grid -> any station)", **q(dep_nnd)},
                {"set": "test regions -> train_cv", **q(test_nnd)}]
    for name in RECOMMENDED:
        m = g.role == f"test_region_{name}"
        nnd_rows.append({"set": f"test_region_{name} -> train_cv",
                         **q(cKDTree(train[["x", "y"]]).query(g.loc[m, ["x", "y"]])[0] / 1000)})

    # CV designs.
    comp, alts, ecdfs, design_blocks, excl_rec = [], {}, {"deployment": dep_nnd, "test regions": test_nnd}, {}, None
    for dname, (kind, param) in DESIGNS.items():
        blocks = block_ids(train, kind, param, SHIFT_KM.get(dname, 0.0))
        Fb, W = features(train, blocks)
        bf = assign_folds(Fb, W, rng)
        fold0 = blocks.map(bf)
        ymean = train.groupby(fold0.to_numpy()).y.mean().sort_values(ascending=False)
        renum = {k: i + 1 for i, k in enumerate(ymean.index)}
        fold = fold0.map(renum)
        alts[dname] = fold
        design_blocks[dname] = blocks
        excl, nnd = cv_buffer(train, fold)
        ecdfs[dname] = nnd
        if dname == RECOMMENDED_DESIGN:
            excl_rec = excl
        fs = fold.value_counts()
        cg = pd.crosstab(fold, train.climate_group, normalize="index")
        overall = train.climate_group.value_counts(normalize=True)
        rz = train.groupby(fold).rootzone_data_eligible.sum()
        sn = train.groupby(fold).apply(lambda x: (x.network == "SNOTEL").mean())
        bsz = blocks.value_counts()
        comp.append({"design": dname, "n_blocks": blocks.nunique(), "stations_per_block_median": bsz.median(),
                     "largest_block_share": round(bsz.iloc[0] / len(train), 3),
                     "fold_stations_min": fs.min(), "fold_stations_max": fs.max(),
                     "fold_rootzone_min": int(rz.min()), "fold_rootzone_max": int(rz.max()),
                     "fold_snotel_share_min": round(sn.min(), 2), "fold_snotel_share_max": round(sn.max(), 2),
                     "climate_share_max_abs_dev": round(float((cg - overall).abs().max().max()), 3),
                     "buffer_dropped_per_fold_mean": round(excl.groupby("fold").size().reindex(range(1, N_FOLDS + 1), fill_value=0).mean(), 1),
                     "buffer_dropped_per_fold_max": int(excl.groupby("fold").size().max()) if len(excl) else 0,
                     **q(nnd)})
        nnd_rows.append({"set": f"CV {dname} val -> train (after {BUFFER_KM:.0f} km buffer)", **q(nnd)})
        print(comp[-1])
    comp = pd.DataFrame(comp)
    comp.to_csv(OUT / "design_comparison.csv", index=False)
    pd.DataFrame(nnd_rows).to_csv(OUT / "nnd_quantiles.csv", index=False)

    # Assignments.
    g["fold"] = pd.NA
    g.loc[train.index, "fold"] = alts[RECOMMENDED_DESIGN]
    g.loc[train.index, "block_id"] = design_blocks[RECOMMENDED_DESIGN]
    cols = ["station_id", "role", "fold", "block_id", "network", "lat_deg", "lon_deg", "STUSPS", "coloc_group",
            "climate_group", "aridity_class", "tc_ai", "tc_tmean_c", "surface_eligible", "surface_data_eligible",
            "rootzone_eligible", "rootzone_data_eligible", "nldas", "has_metrics_noah", "old_windows_surface",
            "old_windows_rootzone"]
    rec = g[cols].rename(columns={"STUSPS": "state", "nldas": "nldas_flag"})
    rec.to_csv(OUT / "assignment_recommended.csv", index=False)
    alt = g[["station_id", "role"]].copy()
    for dname, f in alts.items():
        alt[f"fold_{dname}"] = pd.NA
        alt.loc[train.index, f"fold_{dname}"] = f
    alt.to_csv(OUT / "assignment_alternatives.csv", index=False)
    excl_rec.to_csv(OUT / "cv_buffer_exclusions.csv", index=False)

    # Summaries per split unit (fold k / test region / buffer).
    rec["unit"] = np.where(rec.role == "train_cv", "fold_" + rec.fold.astype(str), rec.role)
    by_net = pd.crosstab(rec.unit, rec.network, margins=True, margins_name="total")
    by_net.to_csv(OUT / "summary_by_network.csv")
    lay = pd.DataFrame({u: counts(g.loc[rec.index[rec.unit == u]]) for u in sorted(rec.unit.unique())}).T
    lay.loc["total_train_cv"] = counts(g[g.role == "train_cv"])
    lay.loc["total_all"] = counts(g)
    lay["top_network_share"] = [round(rec[rec.unit == u].network.value_counts(normalize=True).iloc[0], 2)
                                if u in set(rec.unit) else np.nan for u in lay.index]
    lay.to_csv(OUT / "summary_by_layer.csv")
    cl = pd.crosstab(rec.unit, rec.climate_group, margins=True, margins_name="total")
    cl2 = rec.groupby("unit").agg(median_tc_ai=("tc_ai", "median"), median_tc_tmean_c=("tc_tmean_c", "median"))
    cl.join(cl2.round(2)).to_csv(OUT / "summary_by_climate.csv")
    print(lay.to_string())
    print(by_net.to_string())
    print(cl.to_string())

    maps(g, states, train, alts, design_blocks, ecdfs)


def base_ax(ax, states):
    states.boundary.plot(ax=ax, color=OUTLINE, lw=0.5)
    ax.set_axis_off()
    ax.set_aspect("equal")


def maps(g, states, train, alts, design_blocks, ecdfs):
    (OUT / "maps").mkdir(exist_ok=True)
    regions = [r for r in sorted(g.role.unique()) if r.startswith("test_region")]
    # 1. Recommended folds as small multiples (one highlighted fold per panel) + test regions panel.
    fold = alts[RECOMMENDED_DESIGN]
    fig, axes = plt.subplots(2, 3, figsize=(16, 8), facecolor=SURFACE)
    for k, ax in zip(range(1, N_FOLDS + 1), axes.flat):
        base_ax(ax, states)
        ax.scatter(g.x, g.y, s=4, color=GREY, lw=0)
        m = fold == k
        ax.scatter(train.x[m], train.y[m], s=10, color=SERIES[0], lw=0)
        sub = train[m]
        ax.set_title(f"Fold {k}: {m.sum()} stations, {int(sub.rootzone_data_eligible.sum())} root-zone, "
                     f"SNOTEL {(sub.network == 'SNOTEL').mean():.0%}", fontsize=9.5, color=INK)
    ax = axes.flat[N_FOLDS]
    base_ax(ax, states)
    ax.scatter(g.x, g.y, s=4, color=GREY, lw=0, label="train_cv")
    for i, r in enumerate(regions):
        m = g.role == r
        ax.scatter(g.x[m], g.y[m], s=10, color=SERIES[i], lw=0, label=f"{r.replace('test_region_', '')} ({m.sum()})")
    m = g.role == "buffer_excluded"
    ax.scatter(g.x[m], g.y[m], s=14, marker="x", color=INK, lw=0.8, label=f"buffer excluded ({m.sum()})")
    ax.legend(fontsize=8, frameon=False, loc="lower left")
    ax.set_title("Held-out test regions (used once) and 50 km buffer", fontsize=9.5, color=INK)
    fig.suptitle(f"Recommended split: {RECOMMENDED_DESIGN} spatial-block CV over train_cv stations "
                 f"(blue = validation fold; grey = all other stations), EPSG:5070", color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "maps/recommended_folds.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)

    # 2. Test regions with counts and network mix in the legend.
    fig, ax = plt.subplots(figsize=(11, 8.2), facecolor=SURFACE)
    base_ax(ax, states)
    ax.scatter(g.x, g.y, s=5, color=GREY, lw=0, label="train_cv")
    for i, r in enumerate(regions):
        m = g.role == r
        sub = g[m]
        top = sub.network.value_counts()
        ax.scatter(sub.x, sub.y, s=14, color=SERIES[i], lw=0,
                   label=f"{r.replace('test_region_', '')}: {m.sum()} stations, "
                         f"{int(sub.surface_data_eligible.sum())} surface, {int(sub.rootzone_data_eligible.sum())} root-zone"
                         "\n   " + ", ".join(f"{n} {c}" for n, c in top.items()))
    m = g.role == "buffer_excluded"
    ax.scatter(g.x[m], g.y[m], s=16, marker="x", color=INK, lw=0.8, label=f"buffer excluded (< 50 km): {m.sum()}")
    ax.legend(fontsize=8.5, frameon=False, loc="upper left", bbox_to_anchor=(0.0, -0.01), ncol=2)
    ax.set_title("Held-out test regions (stations, data-eligible surface and root-zone stations, network mix)",
                 color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "maps/test_regions.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)

    # 3. CV designs: block hulls with fold number labels (identity by label, not colour).
    names = list(DESIGNS)
    fig, axes = plt.subplots(2, 4, figsize=(20, 8.5), facecolor=SURFACE)
    for ax, dname in zip(axes.flat, names):
        base_ax(ax, states)
        ax.scatter(g.x, g.y, s=3, color=GREY, lw=0)
        ax.scatter(train.x, train.y, s=4, color=SERIES[0], lw=0)
        blocks, fold = design_blocks[dname], alts[dname]
        kind, param = DESIGNS[dname]
        for b, idx in train.groupby(blocks.to_numpy()).groups.items():
            sub = train.loc[idx]
            k = int(fold.loc[idx].iloc[0])
            if kind == "grid":
                i, j = map(int, b.split("_"))
                s, sh = param * 1000, SHIFT_KM.get(dname, 0.0) * 1000
                x0, y0 = X0 - sh + i * s, Y0 - sh + j * s
                ax.plot([x0, x0 + s, x0 + s, x0, x0], [y0, y0, y0 + s, y0 + s, y0], color=INK2, lw=0.6)
                cx, cy = x0 + s / 2, y0 + s / 2
            else:
                hull = MultiPoint(list(zip(sub.x, sub.y))).convex_hull.buffer(15_000)
                ax.plot(*hull.exterior.xy, color=INK2, lw=0.6)
                cx, cy = sub.x.mean(), sub.y.mean()
            ax.text(cx, cy, str(k), fontsize=7 if param in (100, 60) else 9, ha="center", va="center", color=INK,
                    fontweight="bold")
        ax.set_title(f"{dname}: {blocks.nunique()} blocks", fontsize=10, color=INK)
    fig.suptitle("CV block designs compared (digit = fold of the block; blue = train_cv stations, grey = test/buffer)",
                 color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "maps/cv_designs.png", dpi=130, facecolor=SURFACE)
    plt.close(fig)

    # 4. NND ECDFs.
    fig, ax = plt.subplots(figsize=(9, 5.5), facecolor=SURFACE)
    show = ["deployment", "test regions", "grid100", "grid300", "kmeans30"]
    for i, k in enumerate(show):
        a = np.sort(ecdfs[k])
        y = np.arange(1, len(a) + 1) / len(a)
        ax.plot(a, y, color=SERIES[i], lw=2, label=k)
        j = np.searchsorted(y, 0.5)
        ax.text(a[j] * 1.05, 0.5 + 0.06 * (i - 2), k, fontsize=8, color=INK2)
    ax.set_xscale("log")
    ax.set_xlim(1, 1500)
    ax.set_xlabel("distance to nearest training station [km]", color=INK)
    ax.set_ylabel("cumulative fraction", color=INK)
    ax.axvline(BUFFER_KM, color=MUTED, lw=0.8, ls=":")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_title("Nearest-neighbour distance: deployment vs held-out test vs CV validation", color=INK, loc="left")
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "maps/nnd_ecdf.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)


if __name__ == "__main__":
    main()
