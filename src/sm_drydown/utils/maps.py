"""Shared drawing for station maps: CONUS Albers equal-area projection (EPSG:5070), Census state
outlines, chart colour tokens and a single-hue blue ramp, and a figure writer.
"""

from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import pandas as pd

CRS = "EPSG:5070"                                         # CONUS Albers equal area
NOT_CONUS = {"AK", "HI", "PR", "VI", "GU", "MP", "AS"}
# Chart tokens (light theme) and a single-hue blue ramp, light to dark.
SURFACE, INK, INK2, MUTED, OUTLINE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#c3c2b7"
RAMP = ["#b7d3f6", "#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281", "#0d366b"]
BLUE = RAMP[3]
CMAP = LinearSegmentedColormap.from_list("blue", RAMP)


def station_xy(stations: pd.DataFrame) -> pd.DataFrame:
    """station_id with projected x, y [m] in CRS."""
    points = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations["lon_deg"], stations["lat_deg"]),
                              crs="EPSG:4326").to_crs(CRS)
    return stations.assign(x=points.geometry.x, y=points.geometry.y)[["station_id", "x", "y"]]


def conus_states(path: Path) -> gpd.GeoDataFrame:
    states = gpd.read_file(path)
    return states[~states["STUSPS"].isin(NOT_CONUS)].to_crs(CRS)


def save(fig, out: Path, footnote: str = ""):
    if footnote:
        fig.text(0.02, 0.01, footnote, color=MUTED, fontsize=8.5, va="bottom")
    fig.tight_layout(rect=(0, 0.035 if footnote else 0, 1, 0.95), h_pad=3.5)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=SURFACE)
    plt.close(fig)
