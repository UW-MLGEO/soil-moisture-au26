"""Gridded-product readers (src/sm_drydown/ingest) on small synthetic inputs: no network, no data files.

Covers EASE-Grid 2.0 9 km cell math, the DMR++ chunk reader, the SMAP L4 per-granule cache rule and
daily aggregation (>= 6 of 8 three-hourly values, precipitation flux x 86400 -> mm/d), the SPL4SMLM
land-constants reader, NLDAS Giovanni CSV parsing, its daily rule and request cache, the
Earthdata credential lookup, and GLDAS soil-texture cell sampling, unit conversion and cache rule.
"""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zlib

import numpy as np
import pandas as pd

from sm_drydown.ingest import dmrpp, earthdata, ease2, l4, l4_constants, nldas

GID = "SMAP_L4_SM_gph_{}_Vv8010_001.h5"


class Ease2Cells(unittest.TestCase):
    def test_known_station(self):
        """ARM/Anthony (37.2134 N, 98.0969 W) falls in cell (320, 877), the cell the existing cache uses."""
        self.assertEqual(ease2.containing_cell(37.2134, -98.0969), (320, 877))

    def test_grid_origin_matches_projection(self):
        """The west edge (180 W) projects to X_ORIGIN, so the constants agree with EPSG:6933."""
        x, _ = ease2._TO_GRID.transform(-180.0, 0.0)
        self.assertAlmostEqual(x, ease2.X_ORIGIN, places=3)
        self.assertAlmostEqual(x + ease2.N_COLUMNS * ease2.CELL_M, -ease2.X_ORIGIN, places=3)

    def test_equator_and_meridian_boundaries(self):
        """The equator and the prime meridian are cell boundaries (row 811|812, column 1927|1928); points 0.1 m
        either side fall in the neighbouring cells. (Exactly on the line the side is set by float rounding.)"""
        self.assertEqual(ease2.containing_cell(-1e-6, 1e-6), (812, 1928))
        self.assertEqual(ease2.containing_cell(1e-6, -1e-6), (811, 1927))

    def test_antimeridian_columns(self):
        """180 W is column 0 and +180 exactly (the east edge) is clamped to the last column, 3855."""
        self.assertEqual(ease2.containing_cell(10.0, -180.0)[1], 0)
        self.assertEqual(ease2.containing_cell(10.0, 180.0)[1], ease2.N_COLUMNS - 1)

    def test_polar_edge(self):
        """The grid ends near 85.04 deg: 85.0 N is row 0, 85.0 S the last row, and beyond raises ValueError."""
        self.assertEqual(ease2.containing_cell(85.0, 0.0)[0], 0)
        self.assertEqual(ease2.containing_cell(-85.0, 0.0)[0], ease2.N_ROWS - 1)
        with self.assertRaises(ValueError):
            ease2.containing_cell(85.1, 0.0)
        with self.assertRaises(ValueError):
            ease2.containing_cell(-89.0, 0.0)

    def test_center_round_trip(self):
        """Cell centres of the corner and interior cells map back to the same cell (arrays and scalars)."""
        rows, cols = np.array([0, 1623, 320, 812]), np.array([0, 3855, 877, 1928])
        lat, lon = ease2.cell_center(rows, cols)
        r, c = ease2.containing_cell(lat, lon)
        np.testing.assert_array_equal(r, rows)
        np.testing.assert_array_equal(c, cols)
        self.assertEqual(ease2.containing_cell(*ease2.cell_center(320, 877)), (320, 877))

    def test_window(self):
        """The window spans the min to max row and column of the cells, stop exclusive."""
        self.assertEqual(ease2.window([(5, 9), (2, 30), (7, 1)]), (slice(2, 8), slice(1, 31)))


def _dmrpp_xml(chunks, filters="shuffle deflate", fill="-9999."):
    chunk_xml = "".join(f'<dmrpp:chunk offset="{o}" nBytes="{n}" chunkPositionInArray="[{p[0]},{p[1]}]"/>'
                        for p, o, n in chunks)
    return f"""<?xml version="1.0"?>
<Dataset xmlns="http://xml.opendap.org/ns/DAP/4.0#" xmlns:dmrpp="http://xml.opendap.org/dap/dmrpp/1.0.0#" name="t.h5">
  <Dimension name="y" size="4"/><Dimension name="x" size="6"/>
  <Group name="G">
    <Float32 name="v"><Dim name="/y"/><Dim name="/x"/>
      <Attribute name="_FillValue" type="Float32"><Value>{fill}</Value></Attribute>
      <dmrpp:chunks compressionType="{filters}" fillValue="-9999" byteOrder="LE">
        <dmrpp:chunkDimensionSizes>2 3</dmrpp:chunkDimensionSizes>{chunk_xml}
      </dmrpp:chunks>
    </Float32>
  </Group>
</Dataset>""".encode()


def _shuffle(raw: bytes, itemsize: int) -> bytes:
    return np.frombuffer(raw, np.uint8).reshape(-1, itemsize).T.tobytes()


class DmrppReader(unittest.TestCase):
    def setUp(self):
        self.full = np.arange(24, dtype="<f4").reshape(4, 6)
        blob, chunks = b"", []
        for r0, c0 in ((0, 0), (0, 3), (2, 0)):  # chunk (2, 3) is absent: it must read as fill
            data = zlib.compress(_shuffle(self.full[r0:r0 + 2, c0:c0 + 3].tobytes(), 4))
            chunks.append(((r0, c0), len(blob), len(data)))
            blob += data
        self.blob = blob
        self.array = dmrpp.parse(_dmrpp_xml(chunks), ["/G/v"])["/G/v"]
        self.fetch = lambda url, offset, n: self.blob[offset:offset + n]

    def test_parse(self):
        """Shape, chunk shape, dtype, filters and _FillValue come from the index."""
        a = self.array
        self.assertEqual((a.shape, a.chunk_shape, a.dtype, a.filters, a.fill),
                         ((4, 6), (2, 3), np.dtype("<f4"), ("shuffle", "deflate"), -9999.0))

    def test_window_across_chunks(self):
        """A window spanning four chunks is assembled from inflated, unshuffled chunks; the absent chunk is fill."""
        got = dmrpp.read_window("u", self.array, (slice(1, 4), slice(1, 5)), self.fetch)
        want = self.full[1:4, 1:5].copy()
        want[1:, 2:] = -9999.0  # rows 2-3, columns 3-4 sit in the absent chunk
        np.testing.assert_array_equal(got, want)

    def test_filter_order_in_index_irrelevant(self):
        """An index listing 'deflate shuffle' decodes the same as 'shuffle deflate' (HDF5's write order is fixed)."""
        swapped = dmrpp.parse(_dmrpp_xml(self.array.chunks, filters="deflate shuffle"), ["/G/v"])["/G/v"]
        got = dmrpp.read_window("u", swapped, (slice(0, 2), slice(0, 3)), self.fetch)
        np.testing.assert_array_equal(got, self.full[0:2, 0:3])

    def test_only_overlapping_chunks_fetched(self):
        """A window inside one chunk fetches only that chunk's bytes."""
        calls = []
        dmrpp.read_window("u", self.array, (slice(0, 2), slice(3, 5)),
                          lambda u, o, n: calls.append(o) or self.blob[o:o + n])
        self.assertEqual(calls, [self.array.chunks[1][1]])

    def test_unsupported_filter(self):
        """An unknown HDF5 filter raises instead of returning wrong values."""
        with self.assertRaises(ValueError):
            dmrpp.parse(_dmrpp_xml([((0, 0), 0, 1)], filters="deflate szip"), ["/G/v"])

    def test_missing_array(self):
        """Asking for an array the index lacks raises ValueError."""
        with self.assertRaises(ValueError):
            dmrpp.parse(_dmrpp_xml([((0, 0), 0, 1)]), ["/G/other"])


def _granule_table(cells, values=None, drop=None):
    table = pd.DataFrame(cells, columns=["row", "column"])
    for k, col in enumerate(l4.L4_VARIABLES.values()):
        table[col] = values[k] if values is not None else 0.1
    return table.drop(columns=drop) if drop else table


class L4Cache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.cells = {(320, 877), (321, 886)}

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_and_extra_cells(self):
        """A table with every requested cell and variable is valid, also when it holds extra cells."""
        path = self.dir / "a.csv"
        _granule_table(sorted(self.cells | {(1, 1)})).to_csv(path, index=False)
        self.assertTrue(l4.cached(path, self.cells))

    def test_missing_file(self):
        """No file: invalid (to be read)."""
        self.assertFalse(l4.cached(self.dir / "absent.csv", self.cells))

    def test_missing_cell(self):
        """A table lacking one requested cell is invalid."""
        path = self.dir / "b.csv"
        _granule_table([(320, 877)]).to_csv(path, index=False)
        self.assertFalse(l4.cached(path, self.cells))

    def test_missing_column(self):
        """A table lacking one variable column (e.g. an older cache without precipitation) is invalid."""
        path = self.dir / "c.csv"
        _granule_table(sorted(self.cells), drop=["l4_precip_flux"]).to_csv(path, index=False)
        self.assertFalse(l4.cached(path, self.cells))

    def test_write_cache_atomic(self):
        """write_cache leaves only the final file, no .part."""
        path = self.dir / "d.csv"
        l4.write_cache(_granule_table(sorted(self.cells)), path)
        self.assertTrue(path.exists())
        self.assertFalse(Path(f"{path}.part").exists())

    def test_cells_table_fill(self):
        """Values are picked at the cells' offsets in the window, and -9999 becomes NaN."""
        win = (slice(10, 12), slice(20, 23))
        grid = {name: np.arange(6, dtype="f4").reshape(2, 3) + k for k, name in enumerate(l4.L4_VARIABLES)}
        grid["sm_surface"][1, 2] = l4.FILL
        out = l4.cells_table(grid, [(10, 20), (11, 22)], win)
        self.assertEqual(out["l4_sm_rootzone"].tolist(), [1.0, 6.0])
        self.assertTrue(np.isnan(out.loc[1, "l4_sm_surface"]))

    def test_center_time(self):
        """The granule's centre time comes from its id, in UTC; a name without one raises."""
        self.assertEqual(l4.center_time(GID.format("20150401T223000")), pd.Timestamp("2015-04-01 22:30", tz="UTC"))
        with self.assertRaises(ValueError):
            l4.center_time("no_time_here.h5")


class L4Daily(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.cell_of = {"A/one": (10, 20), "B/two": (11, 21)}

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, day, hours, sm=0.2, flux=1 / 86400.0, nan_hours=()):
        ids = []
        for h in hours:
            gid = GID.format(f"{day}T{h:02d}3000")
            values = [[np.nan if h in nan_hours else sm, sm + 0.1], [0.3, 0.3], [5.0, 0.0], [flux, 2 * flux]]
            _granule_table([(10, 20), (11, 21)], values).to_csv(self.dir / f"{gid}.csv", index=False)
            ids.append(gid)
        return ids

    def test_six_of_eight_rule(self):
        """A UTC day with 8 or 6 values is kept, one with 5 is dropped; a NaN sm_surface does not count."""
        ids = (self._write("20150401", range(1, 24, 3))                         # 8 values
               + self._write("20150402", [1, 4, 7, 10, 13, 16])                # 6 values
               + self._write("20150403", [1, 4, 7, 10, 13, 16, 19], nan_hours=(4, 7)))  # 7 granules, 5 valid
        out = l4.daily_from_cache(self.dir, ids, self.cell_of)
        a = out[out.station_id == "A/one"].set_index("date")
        self.assertEqual(a["l4_n_values"].to_dict(),
                         {pd.Timestamp("2015-04-01"): 8, pd.Timestamp("2015-04-02"): 6})
        b = out[out.station_id == "B/two"]
        self.assertEqual(len(b), 3)  # B's sm_surface is never NaN, so its third day has 7 values

    def test_precip_flux_to_mm_per_day(self):
        """Mean flux (kg m-2 s-1) x 86400 gives mm per UTC day: 1/86400 -> 1 mm, 2/86400 -> 2 mm."""
        ids = self._write("20150401", range(1, 24, 3))
        out = l4.daily_from_cache(self.dir, ids, self.cell_of).set_index("station_id")
        self.assertAlmostEqual(out.loc["A/one", "l4_precip_mm"], 1.0)
        self.assertAlmostEqual(out.loc["B/two", "l4_precip_mm"], 2.0)
        self.assertNotIn("l4_precip_flux", out.columns)

    def test_columns_and_cells(self):
        """Output columns and order match the published l4_daily.csv.gz, with each station's EASE cell."""
        ids = self._write("20150401", range(1, 24, 3))
        out = l4.daily_from_cache(self.dir, ids, self.cell_of)
        self.assertEqual(list(out.columns), ["station_id", "date", "l4_sm_surface", "l4_sm_rootzone", "l4_snow_mass",
                                             "l4_precip_mm", "l4_n_values", "l4_row", "l4_column"])
        self.assertEqual(out.set_index("station_id").loc["B/two", ["l4_row", "l4_column"]].tolist(), [11, 21])

    def test_day_boundary(self):
        """The 22:30 granule (21-24 UTC) belongs to its own date, not the next."""
        ids = self._write("20150401", range(1, 24, 3))
        three = l4.three_hourly_from_cache(self.dir, ids, self.cell_of)
        self.assertEqual(three["time_utc"].max(), pd.Timestamp("2015-04-01 22:30", tz="UTC"))
        out = l4.daily(three, self.cell_of)
        self.assertEqual(out["date"].unique().tolist(), [pd.Timestamp("2015-04-01")])


GIOVANNI_CSV = """prod_name,NLDAS_NOAH0125_H.2.0
param_short_name,SoilM_0_10cm
unit,kg m-2
undef,-9999
lat,37.1875
lon,-98.0625

Timestamp (UTC),Value
{rows}
"""


def _giovanni(values, start="2015-04-01 00:00"):
    times = pd.date_range(start, periods=len(values), freq="h")
    return GIOVANNI_CSV.format(rows="\n".join(f"{t:%Y-%m-%d %H:%M:%S},{v}" for t, v in zip(times, values)))


class Nldas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_csv(self):
        """Header metadata is parsed, times are UTC, and the undef value (-9999) becomes NaN."""
        path = self.dir / "SoilM_0_10cm.csv"
        path.write_text(_giovanni([25.0, -9999, 30.5]))
        meta, frame = nldas.read_csv(path)
        self.assertEqual((meta["unit"], meta["lat"]), ("kg m-2", "37.1875"))
        self.assertEqual(str(frame["time_utc"].dt.tz), "UTC")
        self.assertTrue(np.isnan(frame.loc[1, "value"]))
        self.assertEqual(frame.loc[2, "value"], 30.5)

    def test_daily_20_of_24(self):
        """A UTC day with 20 valid hours is kept, one with 19 (5 undef) is dropped."""
        day1 = [10.0] * 20 + [np.nan] * 4
        day2 = [20.0] * 19 + [np.nan] * 5
        index = pd.date_range("2015-04-01", periods=48, freq="h", tz="UTC")
        out = nldas.daily_mean(pd.Series(day1 + day2, index=index))
        self.assertEqual(out.to_dict(), {pd.Timestamp("2015-04-01"): 10.0})

    def test_daily_total_rainfall(self):
        """Hourly Rainf (kg m-2 per hour) sums to mm per UTC day; a day with 20 valid hours is scaled to 24 hours
        (mean x 24), a day with 19 is dropped."""
        day1 = [0.5] * 24
        day2 = [1.0] * 20 + [np.nan] * 4
        day3 = [1.0] * 19 + [np.nan] * 5
        index = pd.date_range("2015-04-01", periods=72, freq="h", tz="UTC")
        out = nldas.daily_total(pd.Series(day1 + day2 + day3, index=index))
        self.assertEqual(out.to_dict(), {pd.Timestamp("2015-04-01"): 12.0, pd.Timestamp("2015-04-02"): 24.0})

    def _cached_dir(self, request, status="successful", files=("SWE.csv",), write=True):
        d = self.dir / "site_SWE"
        d.mkdir(exist_ok=True)
        if write:
            (d / "SWE.csv").write_text(_giovanni([1.0]))
        (d / nldas.MANIFEST).write_text(json.dumps({"request": request, "status": status, "files": list(files)}))
        return d

    def test_cache_rule(self):
        """A cached request is reused only when the recorded request matches, status is successful and the
        CSV exists; any other request, status or a missing file means it must be fetched."""
        from datetime import datetime
        req = nldas.describe("SWE", 37.2134, -98.0969, datetime(2015, 4, 1), datetime(2025, 12, 31, 23, 59, 59))
        self.assertEqual(nldas.cached(self._cached_dir(req), req), [self.dir / "site_SWE" / "SWE.csv"])
        other = nldas.describe("SWE", 37.0, -98.0969, datetime(2015, 4, 1), datetime(2025, 12, 31, 23, 59, 59))
        self.assertIsNone(nldas.cached(self._cached_dir(req), other))
        self.assertIsNone(nldas.cached(self._cached_dir(req, status="failed"), req))
        (self.dir / "site_SWE" / "SWE.csv").unlink()
        self.assertIsNone(nldas.cached(self._cached_dir(req, write=False), req))
        self.assertIsNone(nldas.cached(self.dir / "nowhere", req))

    def test_request_record_matches_existing_cache(self):
        """The request record has the keys and values of the existing cache's request.json files."""
        from datetime import datetime
        req = nldas.describe("SWE", 37.2134, -98.0969, datetime(2015, 4, 1), datetime(2025, 12, 31, 23, 59, 59))
        self.assertEqual(req, {"collection_id": "C2069246977-GES_DISC", "variables": ["NLDAS_NOAH0125_H_2_0_SWE"],
                               "start_utc": "2015-04-01T00:00:00", "stop_utc": "2025-12-31T23:59:59",
                               "bbox_wsen_deg": None, "point_lon_lat_deg": [-98.0969, 37.2134],
                               "format": "text/csv"})
        self.assertEqual(nldas.site_dir(Path("c"), "ARM_Anthony", "SWE", datetime(2015, 4, 1),
                                        datetime(2025, 12, 31, 23, 59, 59)),
                         Path("c/NLDAS_NOAH0125_H_2.0/ARM_Anthony_SWE_20150401_20251231"))


class LandConstants(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _h5(self, units_override=None):
        import h5py
        path = self.dir / "lmc.h5"
        with h5py.File(path, "w") as f:
            g = f.create_group(l4_constants.GROUP)
            for k, (name, (_, units)) in enumerate(l4_constants.CONSTANTS.items()):
                data = np.arange(30, dtype="f4").reshape(5, 6) + k
                data[4, 5] = l4_constants.FILL
                d = g.create_dataset(name, data=data)
                d.attrs["units"] = np.bytes_((units_override or {}).get(name, units))
        return path

    def test_read_cells(self):
        """Constants are read at (row, column) cells; -9999 becomes NaN."""
        out = l4_constants.read_cells(self._h5(), [(1, 2), (4, 5)])
        self.assertEqual(out["l4_porosity"].iloc[0], 8.0)       # row 1, col 2 of arange(30) + 0
        self.assertEqual(out["l4_wilting_point"].iloc[0], 9.0)  # second constant, offset by 1
        self.assertTrue(np.isnan(out["l4_porosity"].iloc[1]))

    def test_units_checked(self):
        """A constant whose stated units differ from the expected ones raises."""
        with self.assertRaises(ValueError):
            l4_constants.read_cells(self._h5({"clsm_poros": "percent"}), [(0, 0)])

    def test_valid_file(self):
        """A file is valid only with the archive's size and MD5; missing or altered files are not."""
        path = self.dir / "f.bin"
        path.write_bytes(b"abc")
        md5 = hashlib.md5(b"abc").hexdigest()
        self.assertTrue(l4_constants.valid(path, 3, md5))
        self.assertFalse(l4_constants.valid(path, 4, md5))
        self.assertFalse(l4_constants.valid(path, 3, "0" * 32))
        self.assertFalse(l4_constants.valid(self.dir / "absent", 3, md5))


class LoginRedirect(unittest.TestCase):
    """earthdata.login_get follows Giovanni's OAuth redirect and sends the password only to Earthdata Login."""

    def test_credentials_only_to_urs_and_html_is_not_csv(self):
        class Resp:
            def __init__(self, status, location=None, content=b""):
                self.status_code, self.headers, self.content = status, ({"location": location} if location else {}), content

        calls = []
        hops = {"https://api.giovanni.earthdata.nasa.gov/proxy-timeseries?x=1":
                Resp(302, "https://urs.earthdata.nasa.gov/oauth/authorize?client_id=c"),
                "https://urs.earthdata.nasa.gov/oauth/authorize?client_id=c":
                Resp(302, "https://api.giovanni.earthdata.nasa.gov/callback?code=k"),
                "https://api.giovanni.earthdata.nasa.gov/callback?code=k": Resp(200, content=b"prod_name,NLDAS\n")}

        class Session:
            def mount(self, *a):
                pass

            def get(self, url, auth=None, **kw):
                calls.append((url.split("?")[0], auth))
                return hops[url]

        with mock.patch.object(earthdata, "credentials", return_value=("u", "p")), \
                mock.patch.object(earthdata.requests, "Session", Session):
            earthdata._local.__dict__.pop("login_session", None)
            resp = earthdata.login_get("https://api.giovanni.earthdata.nasa.gov/proxy-timeseries?x=1")
            earthdata._local.__dict__.pop("login_session", None)
        self.assertEqual(resp.content, b"prod_name,NLDAS\n")
        self.assertEqual([a for _, a in calls], [None, ("u", "p"), None])
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "x.csv"
            page.write_bytes(b"<!DOCTYPE html>\n<html lang=en, class=x>")
            self.assertFalse(nldas._looks_like_csv(page))  # a login page saved under .csv is rejected

    def test_no_password_raises(self):
        with mock.patch.object(earthdata, "credentials", return_value=(None, None)):
            with self.assertRaises(RuntimeError):
                earthdata.login_get("https://api.giovanni.earthdata.nasa.gov/x")


class EarthdataCredentials(unittest.TestCase):
    def test_strip_query(self):
        """Printed URLs lose their query string (a signed URL's signature)."""
        self.assertEqual(earthdata.strip_query("https://h/f.h5?Signature=x&Key=y"), "https://h/f.h5")

    def test_config_file_lookup(self):
        """With no environment credentials and no ~/.netrc, USER=/PASS= lines of the config file are used;
        with none of them, (None, None)."""
        with tempfile.TemporaryDirectory() as home:
            config = Path(home) / "config"
            config.write_text("USER='someone'\nPASS=secret\n")
            env = {"HOME": home, "EARTHDATA_CONFIG": str(config)}
            with mock.patch.dict(os.environ, env, clear=False):
                for k in ("EARTHDATA_USER", "EARTHDATA_PASS"):
                    os.environ.pop(k, None)
                self.assertEqual(earthdata.credentials(), ("someone", "secret"))
                config.unlink()
                self.assertEqual(earthdata.credentials(), (None, None))

    def test_env_token_preferred(self):
        """EARTHDATA_TOKEN in the environment is returned as is, without any request."""
        with mock.patch.dict(os.environ, {"EARTHDATA_TOKEN": "tok"}), \
                mock.patch.object(earthdata, "session", side_effect=AssertionError("no request expected")):
            self.assertEqual(earthdata.token(), "tok")


if __name__ == "__main__":
    unittest.main()


class TerraClimateDerive(unittest.TestCase):
    """sm_drydown.ingest.terraclimate.derive: aridity index, temperature and rain seasonality from the
    sampled climatology (no Earth Engine call)."""

    def test_aridity_and_seasonality(self):
        import pandas as pd
        from sm_drydown.ingest import terraclimate as TC
        raw = pd.DataFrame({"station_id": ["A", "B"], "pr_yr": [400.0, 1200.0], "pet_yr": [1600.0, 0.0],
                            "tmean": [15.0, 8.0], **{f"pr_m{m:02d}": [10.0, 100.0 if m == 1 else 0.0] for m in range(1, 13)}})
        out = TC.derive(raw)
        self.assertAlmostEqual(out.tc_ai.iat[0], 0.25)
        self.assertTrue(np.isnan(out.tc_ai.iat[1]))            # PET of 0 gives no index, not inf
        self.assertAlmostEqual(out.tc_pr_seasonality.iat[0], 0.0)  # uniform monthly rain
        self.assertGreater(out.tc_pr_seasonality.iat[1], 3)    # all rain in one month


class GldasTexture(unittest.TestCase):
    """sm_drydown.ingest.gldas_texture on a synthetic 4 x 8 global grid (30 deg x 45 deg cells, 60 S-60 N) written
    as a small NetCDF: the containing-cell rule at cell edges and the dateline, fill (no-data) and off-grid points,
    the unit conversion to 0-1 fractions, and the cache rule. No download."""

    LAT = np.array([-45.0, -15.0, 15.0, 45.0])
    LON = np.arange(-157.5, 180.0, 45.0)

    def setUp(self):
        from sm_drydown.ingest import gldas_texture as G
        self.G = G
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        # sand = row + col/100 (fraction) identifies the cell; cell (row 2, col 3) is fill.
        rows, cols = np.meshgrid(np.arange(4), np.arange(8), indexing="ij")
        self.sand = 0.1 * rows + 0.01 * cols
        self.sand[2, 3] = -9999.0

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, scale=1.0, units="-", descending_lat=False):
        import netCDF4
        path = self.dir / name
        lat = self.LAT[::-1] if descending_lat else self.LAT
        with netCDF4.Dataset(path, "w") as ds:
            ds.createDimension("time", 1), ds.createDimension("lat", 4), ds.createDimension("lon", 8)
            ds.createVariable("lat", "f4", ("lat",))[:] = lat
            ds.createVariable("lon", "f4", ("lon",))[:] = self.LON
            for key, var in self.G.VARIABLES.items():
                v = ds.createVariable(var, "f4", ("time", "lat", "lon"), fill_value=-9999.0)
                v.units = units
                field = np.where(self.sand == -9999.0, -9999.0, self.sand * scale)
                if key != "sand":
                    field = np.where(self.sand == -9999.0, -9999.0, 0.5 * scale * np.ones_like(self.sand))
                v[0] = field[::-1] if descending_lat else field
        return path

    def test_grid_geometry(self):
        """Edges come from the centres: south edge 60 S, west edge 180 W, 30 x 45 deg cells, global in longitude."""
        g = self.G.read_grid(self._write("g.nc4"))
        self.assertEqual((g.south, g.west, g.dlat, g.dlon, g.shape, g.global_lon), (-60.0, -180.0, 30.0, 45.0, (4, 8), True))

    def test_cell_edges_and_dateline(self):
        """A point exactly on a cell edge falls in the cell east / north of it (half-open cells); 180 E wraps to
        column 0; the northern grid edge (60 N) and points south of 60 S are off the grid."""
        g = self.G.read_grid(self._write("g.nc4"))
        row, col, inside = self.G.containing_cell(g, [0.0, 0.0, -1e-9, 10.0, 10.0, 60.0, -61.0],
                                                  [0.0, -1e-9, 0.0, 180.0, -180.0, 0.0, 0.0])
        self.assertEqual(list(zip(row[inside], col[inside])), [(2, 4), (2, 3), (1, 4), (2, 0), (2, 0)])
        self.assertEqual(list(inside), [True] * 5 + [False] * 2)

    def test_sample_no_data_and_outside(self):
        """Stations in a fill cell or off the grid get NaN in all three columns and are told apart by status."""
        g = self.G.read_grid(self._write("g.nc4"))
        st = pd.DataFrame({"station_id": ["ok", "fill", "south"], "lat_deg": [45.0, 20.0, -70.0],
                           "lon_deg": [170.0, -20.0, 0.0]})
        out = self.G.sample(g, st)
        self.assertAlmostEqual(out.gldas_sand_frac.iat[0], 0.37, places=6)  # row 3, col 7
        self.assertAlmostEqual(out.gldas_clay_frac.iat[0], 0.5, places=6)
        self.assertTrue(out.loc[1:, self.G.COLUMNS].isna().all().all())
        self.assertEqual(list(out.status), ["ok", "no_data", "outside_grid"])

    def test_fraction_conversion(self):
        """Units '-' are already 0-1 (x1); a percent grid is scaled x0.01, with fill still NaN and a north-to-south
        latitude axis flipped; unknown units are refused rather than guessed."""
        np.testing.assert_allclose(self.G.to_fraction([0.25, -9999.0], "-", -9999.0), [0.25, np.nan])
        np.testing.assert_allclose(self.G.to_fraction([25.0, 100.0], "%"), [0.25, 1.0])
        with self.assertRaises(ValueError):
            self.G.to_fraction([0.5], "kg/kg")
        frac = self.G.read_grid(self._write("f.nc4"))
        pct = self.G.read_grid(self._write("p.nc4", scale=100.0, units="%", descending_lat=True))
        np.testing.assert_allclose(pct.fields["sand"], frac.fields["sand"], equal_nan=True, atol=1e-6)
        self.assertTrue(np.isnan(pct.fields["sand"][2, 3]))

    def test_cache_reused_or_refetched(self):
        """A cached file with the pinned size and SHA-256 is reused without a request; a corrupted one is fetched
        again, and a download that does not match the pin is refused and kept as .part."""
        cache = self.dir / "cache"
        cache.mkdir()
        good = b"gldas soil fractions"
        (cache / self.G.FILENAME).write_bytes(good)
        pin = {"SHA256": hashlib.sha256(good).hexdigest(), "SIZE": len(good)}

        class Resp:
            headers = {"Last-Modified": "x", "ETag": "y"}
            def __init__(self, body): self.body = body
            def raise_for_status(self): pass
            def iter_content(self, n): yield self.body

        from sm_drydown.ingest import earthdata
        with mock.patch.multiple(self.G, **pin), \
                mock.patch.object(earthdata, "get", side_effect=AssertionError("no request expected")):
            path, _ = self.G.fetch(cache)
            self.assertEqual(path.read_bytes(), good)
        (cache / self.G.FILENAME).write_bytes(b"truncated")
        with mock.patch.multiple(self.G, **pin), mock.patch.object(earthdata, "get", return_value=Resp(good)) as get:
            path, record = self.G.fetch(cache)
            get.assert_called_once()
            self.assertEqual((path.read_bytes(), record["sha256"]), (good, pin["SHA256"]))
        (cache / self.G.FILENAME).write_bytes(b"truncated")
        with mock.patch.multiple(self.G, **pin), mock.patch.object(earthdata, "get", return_value=Resp(b"changed")):
            with self.assertRaises(RuntimeError):
                self.G.fetch(cache)
            self.assertTrue((cache / (self.G.FILENAME + ".part")).exists())


def _load_script(name):
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "scripts" / "ingest" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MergePoints(unittest.TestCase):
    """scripts/ingest/merge_points.merge: joins date-adjacent daily tables, refusing unsafe joins."""

    def setUp(self):
        self.merge = _load_script("merge_points").merge
        self.early = pd.DataFrame({"station_id": ["B", "A"], "date": ["2015-03-31", "2015-03-31"], "v": [1.0, 2.0]})
        self.late = pd.DataFrame({"station_id": ["A", "B"], "date": ["2015-04-01", "2015-04-01"], "v": [3.0, 4.0]})

    def test_adjacent_parts_sorted(self):
        out = self.merge([self.late, self.early])
        self.assertEqual(list(zip(out.station_id, out.date)),
                         [("A", "2015-03-31"), ("A", "2015-04-01"), ("B", "2015-03-31"), ("B", "2015-04-01")])

    def test_overlapping_rows_refused(self):
        with self.assertRaises(ValueError):
            self.merge([self.early, self.early.iloc[:1]])

    def test_column_mismatch_refused(self):
        with self.assertRaises(ValueError):
            self.merge([self.early, self.late.rename(columns={"v": "w"})])
