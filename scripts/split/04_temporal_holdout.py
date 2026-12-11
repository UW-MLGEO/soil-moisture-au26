"""Temporal secondary hold-out: probe station-days and active stations by year (2015-2025), and the
trade-offs of holding out the final 1-4 years.

Invocation (from the repository root, after scripts 01 and 03):
    pixi run python scripts/split/04_temporal_holdout.py

Prerequisites (read-only):
    output/splits/proposal_2026-12-08/station_attributes.csv     per-station valid series days by year (script 01)
    output/splits/proposal_2026-12-08/assignment_recommended.csv roles (script 03)
    output/drydown_q_prepared/station_day.parquet                covariate completeness by year

Outputs (output/splits/proposal_2026-12-08/temporal/):
    yearly_by_layer.csv           station-days and active stations per year and layer (all 1,210 and train_cv)
    yearly_by_network.csv         active surface stations per year and network
    yearly_by_role.csv            active stations per year, layer and split role (train_cv, test regions, buffer)
    holdout_options.csv           per option: held-out share of station-days, stations seen in both periods,
                                  stations only in the hold-out, seasonal station-days in the hold-out
    covariate_completeness.csv    share of probe-valid rows with CHIRPS, gridMET PET, LAI, tree cover by year
    yearly_activity.png

Definitions: a station-day is a day the layer series is valid (surface: >= 1 replicate at the
shallowest depth <= 0.105 m; root zone: every profile depth reports). An active station-year has >= 30
valid days. Options hold out calendar years [Y, 2025] and train on [2015, Y-1]. "Seen" stations are
active in at least one training year and one hold-out year: only they measure new-time-same-place.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "output/splits/proposal_2026-12-08"
DAY = REPO / "output/drydown_q_prepared/station_day.parquet"
YEARS = list(range(2015, 2026))
OPTIONS = [2025, 2024, 2023, 2022]
MIN_DAYS_YEAR = 30
SEASONS = {"DJF": [12, 1, 2], "MAM": [3, 4, 5], "JJA": [6, 7, 8], "SON": [9, 10, 11]}
INK, INK2, MUTED, SURFACE = "#0b0b0b", "#52514e", "#898781", "#fcfcfb"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]


def main():
    (OUT / "temporal").mkdir(exist_ok=True)
    a = pd.read_csv(OUT / "station_attributes.csv")
    roles = pd.read_csv(OUT / "assignment_recommended.csv")[["station_id", "role"]]
    a = a.merge(roles, on="station_id")
    rows = []
    for subset, df in [("all_1210", a), ("train_cv", a[a.role == "train_cv"])]:
        for layer in ["surface", "rootzone"]:
            for y in YEARS:
                d = df[f"{layer}_days_{y}"].fillna(0)
                rows.append({"subset": subset, "layer": layer, "year": y, "station_days": int(d.sum()),
                             "active_stations": int((d >= MIN_DAYS_YEAR).sum())})
    yl = pd.DataFrame(rows)
    yl.to_csv(OUT / "temporal/yearly_by_layer.csv", index=False)
    print(yl.pivot_table(index="year", columns=["subset", "layer"], values=["active_stations"]).to_string())

    yn = pd.DataFrame({y: a.assign(act=a[f"surface_days_{y}"].fillna(0) >= MIN_DAYS_YEAR).groupby("network").act.sum()
                       for y in YEARS})
    yn.to_csv(OUT / "temporal/yearly_by_network.csv")
    print(yn.to_string())
    yr = pd.concat({layer: pd.DataFrame({y: a.assign(act=a[f"{layer}_days_{y}"].fillna(0) >= MIN_DAYS_YEAR)
                                         .groupby("role").act.sum() for y in YEARS}) for layer in ["surface", "rootzone"]})
    yr.to_csv(OUT / "temporal/yearly_by_role.csv")
    print(yr.to_string())

    # Seasonal station-days come from the per-year seasonal table written by script 01.
    seas = pd.read_csv(OUT / "seasonal_activity.csv")
    opts = []
    for y0 in OPTIONS:
        hold, trn = [y for y in YEARS if y >= y0], [y for y in YEARS if y < y0]
        for subset, df in [("all_1210", a), ("train_cv", a[a.role == "train_cv"])]:
            for layer in ["surface", "rootzone"]:
                act = pd.DataFrame({y: df[f"{layer}_days_{y}"].fillna(0) >= MIN_DAYS_YEAR for y in YEARS})
                days_h = sum(df[f"{layer}_days_{y}"].fillna(0).sum() for y in hold)
                days_t = sum(df[f"{layer}_days_{y}"].fillna(0).sum() for y in trn)
                in_t, in_h = act[trn].any(axis=1), act[hold].any(axis=1)
                r = {"holdout": f"{y0}-2025" if y0 < 2025 else "2025", "subset": subset, "layer": layer,
                     "train_years": f"2015-{y0 - 1}", "holdout_share_station_days": round(days_h / (days_h + days_t), 3),
                     "holdout_station_days": int(days_h), "stations_seen_both": int((in_t & in_h).sum()),
                     "stations_only_holdout": int((~in_t & in_h).sum()),
                     "stations_only_train": int((in_t & ~in_h).sum())}
                if subset == "all_1210":
                    s = seas[(seas.layer == layer) & seas.year.isin(hold)].groupby("season").station_days.sum()
                    r.update({f"holdout_days_{k}": int(s.get(k, 0)) for k in SEASONS})
                seen = df[in_t & in_h]
                r["seen_top_network_share"] = round(seen.network.value_counts(normalize=True).iloc[0], 2) if len(seen) else np.nan
                r["seen_networks"] = "; ".join(f"{k} {v}" for k, v in seen.network.value_counts().items())
                opts.append(r)
    opts = pd.DataFrame(opts)
    opts.to_csv(OUT / "temporal/holdout_options.csv", index=False)
    print(opts.drop(columns=["seen_networks"]).to_string())

    # Covariate completeness on probe-valid rows (one sensor per station suffices: covariates are per station).
    tbl = pq.read_table(DAY, columns=["sensor_id", "date", "theta_m3m3", "precip_mm", "pet_mm", "lai_m2m2",
                                      "tree_cover_pct", "igbp_class"],
                        filters=[("date", ">=", pd.Timestamp("2015-01-01"))], read_dictionary=["sensor_id", "igbp_class"])
    d = tbl.to_pandas()
    d = d[d.theta_m3m3.notna()]
    d["year"] = d.date.dt.year
    cc = d.groupby("year")[["precip_mm", "pet_mm", "lai_m2m2", "tree_cover_pct", "igbp_class"]].apply(
        lambda x: x.notna().mean()).round(3)
    cc["last_date_with_precip"] = d.dropna(subset=["precip_mm"]).groupby("year").date.max().dt.date
    cc.to_csv(OUT / "temporal/covariate_completeness.csv")
    print(cc.to_string())

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), facecolor=SURFACE)
    for ax, (metric, lab) in zip(axes, [("active_stations", "active stations (>= 30 valid days)"),
                                        ("station_days", "probe station-days [thousands]")]):
        for i, (subset, layer) in enumerate([("all_1210", "surface"), ("all_1210", "rootzone"),
                                             ("train_cv", "surface"), ("train_cv", "rootzone")]):
            s = yl[(yl.subset == subset) & (yl.layer == layer)]
            v = s[metric] / (1000 if metric == "station_days" else 1)
            ax.plot(s.year, v, color=SERIES[i], lw=2, marker="o", ms=4, ls="-" if subset == "all_1210" else "--")
            ax.text(2025.15, v.iloc[-1], f"{layer}, {subset}", fontsize=7.5, color=INK2, va="center")
        ax.axvspan(2022.5, 2025.5, color=MUTED, alpha=0.12, lw=0)
        ax.set_xlim(2014.5, 2028)
        ax.set_ylim(bottom=0)
        ax.set_title(lab, color=INK, fontsize=10, loc="left")
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
    fig.suptitle("Probe data by year, 2015-2025 (shaded: candidate hold-out 2023-2025)", color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "temporal/yearly_activity.png", dpi=140, facecolor=SURFACE)


if __name__ == "__main__":
    main()
