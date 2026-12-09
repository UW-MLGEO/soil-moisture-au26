"""NASA Earthdata Login access: a bearer token, signed file URLs and CMR granule search.

Token, in order of preference (the first one found is used):

1. ``EARTHDATA_TOKEN`` in the environment (an Earthdata Login user token);
2. otherwise the account's own token from URS ``/api/users/find_or_create_token``
   (an unexpired token, or a new one; tokens last 60 days), authenticated with the
   first credentials found in: ``EARTHDATA_USER`` / ``EARTHDATA_PASS`` in the
   environment; the ``urs.earthdata.nasa.gov`` entry of ``~/.netrc``; ``USER=`` /
   ``PASS=`` lines in ``~/.earthdata/config`` (path overridable with
   ``EARTHDATA_CONFIG``).

The token and credentials are held in memory only: never printed, logged or
written, and error messages carry URLs without their query strings (a signed
URL's query is a temporary access grant).
"""

import base64
import netrc
import os
from pathlib import Path
import re
import threading

import pandas as pd
import requests
from urllib.parse import urljoin, urlsplit
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

URS = "https://urs.earthdata.nasa.gov"
URS_HOST = "urs.earthdata.nasa.gov"
CMR_GRANULES = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
CMR_PAGE_SIZE = 2000  # the most CMR returns per page
TIMEOUT = (10, 120)  # seconds to connect, and between bytes read
RETRY = Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
              allowed_methods=None, raise_on_status=False)

_local = threading.local()
_token_lock = threading.Lock()
_token: str | None = None


def session() -> requests.Session:
    """This thread's requests session, retrying connection errors and 429/5xx with backoff."""
    if not hasattr(_local, "session"):
        s = requests.Session()
        s.mount("https://", HTTPAdapter(max_retries=RETRY, pool_maxsize=32))
        _local.session = s
    return _local.session


def strip_query(url: str) -> str:
    """``url`` without its query string, safe to print."""
    return url.split("?", 1)[0]


def credentials(config: Path | None = None) -> tuple[str | None, str | None]:
    """(user, password) from the environment, ~/.netrc or the Earthdata config file; (None, None) if absent."""
    user, password = os.environ.get("EARTHDATA_USER"), os.environ.get("EARTHDATA_PASS")
    if user and password:
        return user, password
    try:
        entry = netrc.netrc().authenticators(URS_HOST)
    except (FileNotFoundError, netrc.NetrcParseError):
        entry = None
    if entry and entry[0] and entry[2]:
        return entry[0], entry[2]
    path = Path(config or os.environ.get("EARTHDATA_CONFIG", "~/.earthdata/config")).expanduser()
    if path.exists():
        values = dict(re.findall(r"^\s*(USER|PASS)\s*=\s*['\"]?([^'\"\n]*?)['\"]?\s*$", path.read_text(), re.M))
        if values.get("USER") and values.get("PASS"):
            return values["USER"], values["PASS"]
    return None, None


def token() -> str:
    """The Earthdata Login bearer token (see the module docstring), fetched once per process."""
    global _token
    if value := os.environ.get("EARTHDATA_TOKEN"):
        return value
    with _token_lock:
        if _token is None:
            user, password = credentials()
            if not user or not password:
                raise RuntimeError("No Earthdata Login credentials: export EARTHDATA_TOKEN, or EARTHDATA_USER and "
                                   "EARTHDATA_PASS, or add urs.earthdata.nasa.gov to ~/.netrc")
            basic = base64.b64encode(f"{user}:{password}".encode()).decode()
            resp = session().post(f"{URS}/api/users/find_or_create_token", headers={"Authorization": f"Basic {basic}"},
                                  timeout=TIMEOUT)
            if resp.status_code != 200:
                raise RuntimeError(f"Earthdata Login token request failed (HTTP {resp.status_code})")
            _token = resp.json()["access_token"]
        return _token


def bearer() -> dict:
    return {"Authorization": f"Bearer {token()}"}


def get(url: str, **kwargs) -> requests.Response:
    """GET with retries and the default timeout."""
    kwargs.setdefault("timeout", TIMEOUT)
    return session().get(url, **kwargs)


def login_get(url: str, max_hops: int = 10) -> requests.Response:
    """GET a URL behind Earthdata Login's OAuth redirect (e.g. Giovanni results, which refuse the bearer token).

    Redirects are followed by hand so the Earthdata username and password go only to
    urs.earthdata.nasa.gov (requests drops credentials on cross-host redirects); the per-thread
    session keeps the cookies the service sets, so later downloads skip the login hop."""
    user, password = credentials()
    if not user or not password:
        raise RuntimeError("Earthdata Login username and password are needed for this download (EARTHDATA_USER/"
                           "EARTHDATA_PASS, ~/.netrc or ~/.earthdata/config); a token alone is not enough")
    if not hasattr(_local, "login_session"):
        s = requests.Session()
        s.mount("https://", HTTPAdapter(max_retries=RETRY, pool_maxsize=32))
        _local.login_session = s
    s = _local.login_session
    for _ in range(max_hops):
        auth = (user, password) if urlsplit(url).netloc == URS_HOST else None
        resp = s.get(url, auth=auth, allow_redirects=False, timeout=TIMEOUT)
        if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("location"):
            url = urljoin(url, resp.headers["location"])
            continue
        return resp
    raise RuntimeError(f"too many redirects for {strip_query(url)}")


def signed_url(href: str) -> str:
    """The URL the DAAC signs for the file at ``href`` (an hour's anonymous access), from the token's redirect."""
    resp = get(href, headers=bearer(), allow_redirects=False)
    location = resp.headers.get("location", "")
    if resp.status_code not in (302, 303, 307) or not location or URS_HOST in location:
        raise RuntimeError(f"could not sign {strip_query(href)} (HTTP {resp.status_code}); is the token current?")
    return location


def cmr_granules(concept_id: str, start: str | None = None, stop: str | None = None) -> list[dict]:
    """UMM-G records of collection ``concept_id`` whose time range meets UTC [start, stop] (ISO, 'Z' or naive=UTC)."""
    params = {"concept_id": concept_id, "page_size": CMR_PAGE_SIZE}
    if start or stop:
        params["temporal"] = f"{_cmr_time(start)},{_cmr_time(stop)}"
    records, headers = [], {}
    while True:
        resp = get(CMR_GRANULES, params=params, headers=headers)
        resp.raise_for_status()
        page = resp.json()["items"]
        records += page
        after = resp.headers.get("CMR-Search-After")
        if len(page) < CMR_PAGE_SIZE or not after:
            return records
        headers = {"CMR-Search-After": after}


def _cmr_time(t: str | None) -> str:
    if not t:
        return ""
    ts = pd.Timestamp(t)
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def data_url(record: dict, suffix: str = ".h5") -> str:
    """A UMM-G record's HTTPS download URL ending in ``suffix``."""
    for u in record["umm"]["RelatedUrls"]:
        if u["Type"] == "GET DATA" and u["URL"].startswith("https://") and u["URL"].endswith(suffix):
            return u["URL"]
    raise ValueError(f"{record['umm']['GranuleUR']}: no HTTPS {suffix} download URL")
