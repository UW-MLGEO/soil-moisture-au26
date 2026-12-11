"""Command-line entry point for src/sm_drydown/ingest/gldas_texture.py: GLDAS 0.25 deg sand, silt and clay
fractions at the cell containing each ISMN station; usage, prerequisites and details are in that module's docstring.

    pixi run python scripts/ingest/fetch_gldas_texture.py [--stations CSV] [--cache-dir DIR] [--out CSV]
"""

from sm_drydown.ingest.gldas_texture import main

if __name__ == "__main__":
    main()
