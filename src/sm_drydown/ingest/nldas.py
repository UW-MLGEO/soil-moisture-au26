"""NLDAS-2 Noah hourly land-surface output at points, via NASA Harmony's Giovanni time-series service.

Product: NLDAS Noah Land Surface Model L4 Hourly 0.125 x 0.125 degree V2.0
(``NLDAS_NOAH0125_H`` 2.0, GES DISC, DOI 10.5067/T4OW83T8EXDO; CMR collection
C2069246977-GES_DISC). Values are those of the 0.125 deg cell nearest the point,
as Giovanni's point time series reports them (one CSV per variable; the cell's
centre is in the CSV header). Timestamps are the UTC start of each hourly record.

Requests: one Harmony OGC EDR ``position`` job per point and variable
(``https://harmony.earthdata.nasa.gov/ogc-api-edr/1.1.0/collections/<collection>/position``,
variable ``NLDAS_NOAH0125_H_2_0_<name>``, output ``text/csv``), authenticated with
the Earthdata bearer token (``sm_drydown.ingest.earthdata``); the job is polled
until it finishes and its one output file downloaded from Giovanni, which needs the
Earthdata username and password at its login redirect (``earthdata.login_get``).

Cache: ``<cache>/NLDAS_NOAH0125_H_2.0/<site>_<variable>_<YYYYMMDD start>_<YYYYMMDD stop>/``
holds ``<variable>.csv`` and ``request.json`` (the request record ``describe``
builds, the Harmony job id, status and file names). A directory is reused without
contacting Harmony when its recorded request equals the new one, its status is
``successful`` and every listed file exists and looks like a CSV (``cached``).
"""

from datetime import datetime
import io
import json
from pathlib import Path
import shutil
import time

import pandas as pd

from sm_drydown.ingest import earthdata

SHORT_NAME = "NLDAS_NOAH0125_H"
VERSION = "2.0"
COLLECTION_ID = "C2069246977-GES_DISC"
DOI = "10.5067/T4OW83T8EXDO"
GIOVANNI_PREFIX = "NLDAS_NOAH0125_H_2_0_"
HARMONY = "https://harmony.earthdata.nasa.gov"
MANIFEST = "request.json"
MIN_HOURS_PER_DAY = 20  # of 24
POLL_SECONDS = 10
JOB_TIMEOUT_SECONDS = 3600
TERMINAL = {"successful", "failed", "canceled", "complete_with_errors"}


def describe(variable: str, lat: float, lon: float, start: datetime, stop: datetime) -> dict:
    """The JSON request record of one point time series (the cache key)."""
    return {"collection_id": COLLECTION_ID, "variables": [GIOVANNI_PREFIX + variable],
            "start_utc": start.isoformat(), "stop_utc": stop.isoformat(), "bbox_wsen_deg": None,
            "point_lon_lat_deg": [lon, lat], "format": "text/csv"}


def site_dir(cache: Path, site: str, variable: str, start: datetime, stop: datetime) -> Path:
    return Path(cache) / f"{SHORT_NAME}_{VERSION}" / f"{site}_{variable}_{start:%Y%m%d}_{stop:%Y%m%d}"


def _looks_like_csv(path: Path) -> bool:
    head = path.read_bytes()[:64]
    return bool(head) and b"," in head and not head.lstrip().startswith(b"<")  # an HTML login page is not a CSV


def cached(directory: Path, request: dict) -> list[Path] | None:
    """Files of a completed request matching ``request`` in ``directory``, or None when absent or invalid."""
    manifest = Path(directory) / MANIFEST
    if not manifest.exists():
        return None
    record = json.loads(manifest.read_text())
    if record.get("request") != request or record.get("status") != "successful":
        return None
    files = [Path(directory) / name for name in record.get("files", [])]
    if not files or not all(f.exists() and _looks_like_csv(f) for f in files):
        return None
    return files


def _job_status(job: str) -> dict:
    resp = earthdata.get(f"{HARMONY}/jobs/{job}", headers=earthdata.bearer())
    resp.raise_for_status()
    return resp.json()


def _submit(request: dict) -> dict:
    lon, lat = request["point_lon_lat_deg"]
    t0 = datetime.fromisoformat(request["start_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ")
    t1 = datetime.fromisoformat(request["stop_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"forceAsync": "true", "coords": f"POINT ({lon} {lat})", "datetime": f"{t0}/{t1}",
            "parameter-name": request["variables"], "f": request["format"], "skipPreview": "true",
            "label": ["sm-drydown"]}
    url = f"{HARMONY}/ogc-api-edr/1.1.0/collections/{request['collection_id']}/position"
    resp = earthdata.session().post(url, json=body, headers=earthdata.bearer(), timeout=earthdata.TIMEOUT)
    if not resp.ok:
        raise RuntimeError(f"Harmony submit failed (HTTP {resp.status_code}): {resp.text[:300]}")
    return resp.json()


def _wait(job: str) -> dict:
    """Poll a job until it ends, resuming it if Harmony paused it."""
    deadline = time.time() + JOB_TIMEOUT_SECONDS
    while time.time() < deadline:
        status = _job_status(job)
        if status["status"] == "paused":
            earthdata.get(f"{HARMONY}/jobs/{job}/resume", headers=earthdata.bearer())
        elif status["status"] in TERMINAL:
            return status
        time.sleep(POLL_SECONDS)
    raise TimeoutError(f"Harmony job {job} did not finish in {JOB_TIMEOUT_SECONDS} s")


def fetch_site(cache: Path, site: str, lat: float, lon: float, start: datetime, stop: datetime,
               variable: str) -> Path:
    """Path of the Giovanni CSV of hourly ``variable`` at (lat, lon), UTC [start, stop]; fetched only if not cached."""
    directory = site_dir(cache, site, variable, start, stop)
    request = describe(variable, lat, lon, start, stop)
    files = cached(directory, request)
    if files is not None:
        return files[0]
    manifest = directory / MANIFEST
    record = json.loads(manifest.read_text()) if manifest.exists() else {}
    job = record.get("harmony_job_id") if record.get("request") == request else None
    status = None
    if job is None:
        status = _submit(request)
        job = status["jobID"]
    if status is None or status.get("status") not in TERMINAL:
        status = _wait(job)
    if status["status"] != "successful":
        raise RuntimeError(f"{directory.name}: Harmony job {job} ended {status['status']}: {status.get('message')}")
    links = [link["href"] for link in status.get("links", []) if link.get("rel") == "data"]
    if len(links) != 1:
        raise RuntimeError(f"{directory.name}: expected one output file, got {len(links)}")
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    resp = earthdata.login_get(links[0])  # Giovanni results sit behind Earthdata Login's OAuth redirect
    resp.raise_for_status()
    path = directory / f"{variable}.csv"
    path.write_bytes(resp.content)
    if not _looks_like_csv(path):
        raise ValueError(f"{path} is not a CSV")
    manifest.write_text(json.dumps({"request": request, "harmony_job_id": job, "status": status["status"],
                                    "num_input_granules": status.get("numInputGranules"),
                                    "files": [path.name]}, indent=2) + "\n")
    return path


def read_csv(path: Path) -> tuple[dict, pd.DataFrame]:
    """A Giovanni time-series CSV: header metadata (key -> value) and hourly ``time_utc, value`` (NaN for undef)."""
    text = Path(path).read_text()
    head, _, body = text.partition("\n\n")
    meta = dict(line.split(",", 1) for line in head.splitlines() if "," in line)
    frame = pd.read_csv(io.StringIO(body))
    frame.columns = ["time_utc", "value"]
    frame["time_utc"] = pd.to_datetime(frame["time_utc"], utc=True)
    undef = float(meta.get("undef", "-9999"))
    frame.loc[frame["value"] == undef, "value"] = float("nan")
    return meta, frame


def daily_mean(values: pd.Series, min_hours: int = MIN_HOURS_PER_DAY) -> pd.Series:
    """UTC-day means of an hourly series indexed by UTC time, for days with >= ``min_hours`` non-missing hours."""
    valid = values.dropna()
    grouped = valid.groupby(valid.index.tz_convert(None).normalize())
    return grouped.mean()[grouped.count() >= min_hours]


def daily_total(values: pd.Series, min_hours: int = MIN_HOURS_PER_DAY) -> pd.Series:
    """UTC-day totals of an hourly accumulation (e.g. Rainf, kg m-2 per hour = mm), for days with >= ``min_hours``
    non-missing hours: the mean of the valid hours times 24, so a day missing a few hours is not undercounted."""
    return daily_mean(values, min_hours) * 24.0
