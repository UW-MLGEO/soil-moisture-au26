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
