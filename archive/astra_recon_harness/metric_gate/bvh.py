import ctypes as ct
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np


@lru_cache(None)
def native():
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / "tree.so")
        subprocess.run(
            [
                os.environ.get("CXX", "c++"),
                "-std=c++17",
                "-O3",
                "-fPIC",
                "-shared",
                str(Path(__file__).with_suffix(".cpp")),
                "-o",
                path,
            ],
            check=True,
        )
        f = ct.CDLL(path).query
        f.argtypes = [ct.c_int, ct.c_void_p, ct.c_int] + [ct.c_void_p] * 4
        f.restype = None
        return f


def query(f, p, o=None):
    f = np.ascontiguousarray(f, "d")
    p = np.ascontiguousarray(p, "d")
    if f.ndim != 3 or f.shape[1:] != (3, 3) or not len(f) or p.shape != (len(p), 3):
        raise ValueError("invalid shape")
    q = np.full_like(p, np.nan)
    ids = np.empty(len(p), "i4")
    if o is not None:
        o = np.ascontiguousarray(o, "d").reshape(3)
    native()(
        len(f),
        f.ctypes.data,
        len(p),
        p.ctypes.data,
        None if o is None else o.ctypes.data,
        q.ctypes.data,
        ids.ctypes.data,
    )
    return q, ids
