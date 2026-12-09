"""Read windows of HDF5 arrays over HTTPS through the file's DMR++ index, without an HDF5 library.

A NASA DAAC publishes ``<file URL>.dmrpp`` (OPeNDAP DMR++, XML) beside each
cloud-hosted HDF5 file. It lists every array's type, dimensions, ``_FillValue``,
filters and, per chunk, the byte offset and size of that chunk inside the file.
``open_arrays`` parses the index for the arrays asked for; ``read_window`` then
fetches only the chunks that overlap a (rows, columns) window as HTTP byte
ranges of the file's signed URL (large ranges in parallel 1 MiB pieces), and
inflates them with ``zlib`` (``deflate``), undoing HDF5 ``shuffle`` and dropping
``fletcher32`` checksums when the index lists those filters.

Supported: 1-D and 2-D numeric arrays with the filters above. Anything else
(other filters, string arrays, compact or contiguous storage) raises
``ValueError`` rather than returning wrong numbers.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import xml.etree.ElementTree as ET
import zlib

import numpy as np

from sm_drydown.ingest import earthdata

DAP = "{http://xml.opendap.org/ns/DAP/4.0#}"
DMRPP = "{http://xml.opendap.org/dap/dmrpp/1.0.0#}"
DTYPES = {"Float32": "f4", "Float64": "f8", "Int8": "i1", "UInt8": "u1", "Byte": "u1", "Int16": "i2",
          "UInt16": "u2", "Int32": "i4", "UInt32": "u4", "Int64": "i8", "UInt64": "u8"}
PIECE = 2**20  # bytes per parallel range request
FETCHES = ThreadPoolExecutor(32)


@dataclass(frozen=True)
class Array:
    """One array's layout from a DMR++ index: shape, chunk shape, dtype, filters, fill and chunk byte ranges."""

    path: str
    shape: tuple
    chunk_shape: tuple
    dtype: np.dtype
    filters: tuple
    fill: float
    chunks: tuple  # ((position tuple in elements), offset, n_bytes)


def parse(xml: bytes, paths: list[str]) -> dict[str, Array]:
    """The arrays at ``paths`` (``/<group>/<name>`` or ``/<name>``) described by a DMR++ document."""
    root = ET.fromstring(xml)
    sizes = {d.get("name"): int(d.get("size")) for d in root.iter(f"{DAP}Dimension")}
    out = {}
    for path in paths:
        *groups, name = path.strip("/").split("/")
        node = root
        for g in groups:
            node = next((e for e in node.findall(f"{DAP}Group") if e.get("name") == g), None)
            if node is None:
                raise ValueError(f"DMR++ has no group {g!r} for {path}")
        element = next((e for e in node if e.get("name") == name and e.tag.removeprefix(DAP) in DTYPES), None)
        if element is None:
            raise ValueError(f"DMR++ has no numeric array {path}")
        out[path] = _array(path, element, sizes)
    return out


def _array(path, element, sizes) -> Array:
    shape = tuple(sizes[d.get("name").rsplit("/", 1)[-1]] for d in element.findall(f"{DAP}Dim"))
    chunks_el = element.find(f"{DMRPP}chunks")
    if chunks_el is None:
        raise ValueError(f"{path}: no chunk list in the DMR++ (compact or unsupported storage)")
    order = "<" if chunks_el.get("byteOrder", "LE") == "LE" else ">"
    dtype = np.dtype(order + DTYPES[element.tag.removeprefix(DAP)])
    filters = tuple(chunks_el.get("compressionType", "").split())
    unknown = set(filters) - {"deflate", "shuffle", "fletcher32"}
    if unknown:
        raise ValueError(f"{path}: unsupported HDF5 filters {sorted(unknown)}")
    dims = chunks_el.find(f"{DMRPP}chunkDimensionSizes")
    chunk_shape = tuple(int(v) for v in dims.text.split()) if dims is not None else shape
    fill = None
    for attr in element.findall(f"{DAP}Attribute"):
        if attr.get("name") == "_FillValue":
            fill = float(attr.find(f"{DAP}Value").text)
    if fill is None:
        fill = float(chunks_el.get("fillValue", "0"))
    chunks = []
    for c in chunks_el.findall(f"{DMRPP}chunk"):
        position = tuple(int(v) for v in c.get("chunkPositionInArray", "[0]").strip("[]").split(","))
        chunks.append((position, int(c.get("offset")), int(c.get("nBytes"))))
    return Array(path, shape, chunk_shape, dtype, filters, fill, tuple(chunks))


def open_arrays(url: str, paths: list[str]) -> dict[str, Array]:
    """Fetch ``<url>.dmrpp`` with the Earthdata token and parse the arrays at ``paths``."""
    resp = earthdata.get(f"{url}.dmrpp", headers=earthdata.bearer())
    if resp.status_code != 200:
        raise RuntimeError(f"DMR++ for {earthdata.strip_query(url)}: HTTP {resp.status_code}")
    return parse(resp.content, paths)


def _range(url: str, start: int, stop: int) -> bytes:
    resp = earthdata.get(url, headers={"Range": f"bytes={start}-{stop - 1}"})
    if resp.status_code != 206 or len(resp.content) != stop - start:
        raise RuntimeError(f"byte range {start}-{stop - 1} of {earthdata.strip_query(url)}: HTTP {resp.status_code}, "
                           f"{len(resp.content)} bytes")
    return resp.content


def fetch_bytes(url: str, offset: int, n_bytes: int) -> bytes:
    """Bytes [offset, offset + n_bytes) of ``url``, as parallel ranges of at most PIECE bytes."""
    edges = list(range(offset, offset + n_bytes, PIECE)) + [offset + n_bytes]
    return b"".join(FETCHES.map(lambda ab: _range(url, *ab), zip(edges[:-1], edges[1:])))


def decode(raw: bytes, array: Array) -> np.ndarray:
    """One stored chunk's bytes as an array of the chunk shape (filters undone in reverse write order)."""
    # HDF5 pipelines write shuffle, then deflate, then fletcher32; undo them in reverse, whatever order the index lists
    data = raw
    if "fletcher32" in array.filters:
        data = data[:-4]
    if "deflate" in array.filters:
        data = zlib.decompress(data)
    if "shuffle" in array.filters:
        size = array.dtype.itemsize
        data = np.frombuffer(data, np.uint8).reshape(size, -1).T.tobytes()
    return np.frombuffer(data, array.dtype).reshape(array.chunk_shape)


def read_window(url: str, array: Array, window: tuple[slice, ...], fetch=fetch_bytes) -> np.ndarray:
    """``array[window]`` (slices with explicit start and stop, step 1) from the chunks that overlap it.

    ``url`` is the data file's (signed) URL; ``fetch(url, offset, n_bytes)`` returns raw chunk bytes.
    Elements in chunks absent from the index hold the fill value, as in HDF5.
    """
    if len(window) != len(array.shape):
        raise ValueError(f"{array.path}: window has {len(window)} dimensions, array {len(array.shape)}")
    lo = [s.start for s in window]
    hi = [s.stop for s in window]
    out = np.full([b - a for a, b in zip(lo, hi)], array.fill, dtype=array.dtype)
    for position, offset, n_bytes in array.chunks:
        c_lo = position
        c_hi = [p + n for p, n in zip(position, array.chunk_shape)]
        a = [max(x, y) for x, y in zip(lo, c_lo)]
        b = [min(x, y) for x, y in zip(hi, c_hi)]
        if any(x >= y for x, y in zip(a, b)):
            continue
        chunk = decode(fetch(url, offset, n_bytes), array)
        src = tuple(slice(x - p, y - p) for x, y, p in zip(a, b, c_lo))
        dst = tuple(slice(x - l, y - l) for x, y, l in zip(a, b, lo))
        out[dst] = chunk[src]
    return out
