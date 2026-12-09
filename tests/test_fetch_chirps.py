"""sm_drydown.ingest.chirps (scripts/ingest/fetch_chirps.py) against a fake HTTP server (no network).

Covers: verified files are not downloaded again; a 429 is retried after Retry-After;
an interrupted transfer resumes with a Range request; a file whose size never matches
Content-Length is not accepted.
"""

import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import urllib.error

from sm_drydown.ingest import chirps as fetch_chirps

BODY = b"netCDF bytes for one year" * 100
FAST = {"pause": 0, "first_wait": 0, "max_wait": 0}


class Response(io.BytesIO):
    """Minimal urlopen response: a byte stream with status and headers."""

    def __init__(self, body, status=200, headers=None):
        super().__init__(body)
        self.status = status
        self.headers = headers or {}


class FakeServer:
    """Serves BODY; optionally fails or truncates responses according to a script of events."""

    def __init__(self, events=()):
        self.events = list(events)
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append((request.get_method(), request.headers.get("Range")))
        event = self.events.pop(0) if self.events else "ok"
        if event == "429":
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, None)
        if request.get_method() == "HEAD":
            return Response(b"", headers={"Content-Length": str(len(BODY)), "Last-Modified": "Tue, 19 Jan 2021"})
        start = int(request.headers["Range"].split("=")[1].rstrip("-")) if request.headers.get("Range") else 0
        body = BODY[start:]
        if event == "truncate":
            body = body[:len(body) // 2]
        return Response(body, status=206 if start else 200)


def run(out_dir, server, years=(2020,)):
    with mock.patch.object(fetch_chirps.urllib.request, "urlopen", server):
        return fetch_chirps.fetch(Path(out_dir), years, **FAST)


class FetchChirpsTests(unittest.TestCase):
    def test_download_records_checksum_and_provenance_then_skips_verified_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run(tmp, FakeServer()), {"verified": 0, "downloaded": 1})
            name = fetch_chirps.file_name(2020)
            self.assertEqual((Path(tmp) / name).read_bytes(), BODY)
            self.assertEqual(fetch_chirps.read_sums(Path(tmp))[name], hashlib.sha256(BODY).hexdigest())
            self.assertIn("Tue, 19 Jan 2021", (Path(tmp) / "provenance.tsv").read_text())
            quiet = FakeServer()
            self.assertEqual(run(tmp, quiet), {"verified": 1, "downloaded": 0})
            self.assertEqual(quiet.requests, [])                     # no network for a verified file

    def test_rate_limit_is_retried_and_interrupted_transfer_resumes(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = FakeServer(["429", "ok", "truncate", "ok"])     # HEAD 429, HEAD, GET half, GET rest
            run(tmp, server)
            self.assertEqual((Path(tmp) / fetch_chirps.file_name(2020)).read_bytes(), BODY)
            self.assertEqual(server.requests[-1][1], f"bytes={len(BODY) // 2}-")   # resumed, not restarted

    def test_file_that_never_reaches_content_length_is_rejected(self):
        def one_byte_short(request, timeout=None):     # server promises one byte more than it sends
            if request.get_method() == "HEAD":
                return Response(b"", headers={"Content-Length": str(len(BODY) + 1)})
            return Response(BODY)

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(fetch_chirps.urllib.request, "urlopen", one_byte_short):
                with self.assertRaisesRegex(RuntimeError, "never matched"):
                    fetch_chirps.fetch(Path(tmp), (2020,), **FAST)
            self.assertFalse((Path(tmp) / fetch_chirps.file_name(2020)).exists())
            self.assertNotIn(fetch_chirps.file_name(2020), fetch_chirps.read_sums(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
