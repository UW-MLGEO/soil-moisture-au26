"""Repository-relative data locations, kept in one place.

``DATA_ROOT`` is ``<repo>/output`` (git-ignored) unless the environment variable
``SM_DRYDOWN_DATA`` names another folder. Scripts take these as CLI defaults, so
every location can still be overridden per run.
"""

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DATA_ROOT = Path(os.environ.get("SM_DRYDOWN_DATA", REPO / "output"))
PREPARED = DATA_ROOT / "drydown_q_prepared"
GRIDDED_POINTS = DATA_ROOT / "gridded_points"
L4_LAND_CONSTANTS = DATA_ROOT / "smap_l4_land_constants"


def local_data_path(p) -> Path:
    """A data path recorded elsewhere, e.g. in a run manifest written on Hyak with another SM_DRYDOWN_DATA,
    as a local path: returned unchanged if it exists; otherwise the part after its last ``output``
    component is placed under DATA_ROOT, if that exists. Anything else is returned unchanged."""
    p = Path(p)
    if p.exists() or "output" not in p.parts:
        return p
    parts = p.parts
    i = len(parts) - 1 - parts[::-1].index("output")
    q = DATA_ROOT.joinpath(*parts[i + 1:])
    return q if q.exists() else p
