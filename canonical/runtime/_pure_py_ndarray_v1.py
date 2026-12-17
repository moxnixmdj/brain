"""Pure-Python zero-dependency 1D/2D integer/bool ndarray subset.

Allows integer-grid kernels (such as minimal_arc3_agent_v1) to execute cleanly
in zero-external-dependency Python 3.11 sandboxes without requiring numpy.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Sequence, Tuple, Union

int8 = int
int16 = int
int32 = int
int64 = int
bool_ = bool


def _infer_dtype(val: Any) -> type:
    if isinstance(val, bool):
        return bool
    if isinstance(val, int):
        return int
    if isinstance(val, float):
        return float
    return int


def _to_nested(obj: Any, dtype: Any = None) -> tuple[list[Any], tuple[int, ...], type]:
    if isinstance(obj, ndarray):
        dt = dtype or obj.dtype
        data = obj.tolist()
        if dt is bool:
            if obj.ndim == 2:
                data = [[bool(x) for x in r] for r in data]
            else:
                data = [bool(x) for x in data]
        elif dt is int:
            if obj.ndim == 2:
                data = [[int(x) for x in r] for r in data]
            else:
                data = [int(x) for x in data]
        elif dt is float:
            if obj.ndim == 2:
                data = [[float(x) for x in r] for r in data]
            else:
                data = [float(x) for x in data]
        return data, obj.shape, dt
    if isinstance(obj, (list, tuple)):
        if len(obj) == 0:
            return [], (0,), dtype or int
        if isinstance(obj[0], (list, tuple, ndarray)):
            rows = []
            dt = dtype
            for r in obj:
                rr = r.tolist() if isinstance(r, ndarray) else list(r)
                if dt is None and rr:
                    dt = _infer_dtype(rr[0])
                rows.append(rr)
            dt = dt or int
            cast = bool if dt is bool else (float if dt is float else int)
            rows = [[cast(x) for x in r] for r in rows]
            return rows, (len(rows), len(rows[0]) if rows else 0), dt
        dt = dtype or _infer_dtype(obj[0])
        cast = bool if dt is bool else (float if dt is float else int)
        return [cast(x) for x in obj], (len(obj),), dt
    dt = dtype or _infer_dtype(obj)
    return [dt(obj)], (1,), dt


class _MGrid:
    def __getitem__(self, item: Any) -> "tuple[ndarray, ndarray]":
        if not isinstance(item, tuple) or len(item) != 2:
            raise IndexError("mgrid supports 2D slices")
        s0, s1 = item
        r0 = range(int(s0.start or 0), int(s0.stop), int(s0.step or 1))
        r1 = range(int(s1.start or 0), int(s1.stop), int(s1.step or 1))
        g0 = [[y for _ in r1] for y in r0]
        g1 = [[x for x in r1] for _ in r0]
        return ndarray(g0, int), ndarray(g1, int)


mgrid = _MGrid()


class ndarray:
    def __init__(self, data: Any, dtype: Any = None) -> None:
        if isinstance(data, tuple) and all(isinstance(x, int) for x in data):
            raise TypeError("Use zeros/ones/full for shape allocation")
        nested, shp, dt = _to_nested(data, dtype)
        self._data = nested
        self.shape = shp
        self.ndim = len(shp)
        self.dtype = dt
        self.size = shp[0] * shp[1] if len(shp) == 2 else shp[0]

    def __len__(self) -> int:
        return self.shape[0]

    def __iter__(self):
        if self.ndim == 1:
            return iter(self._data)
        return (ndarray(r, self.dtype) for r in self._data)

    def copy(self) -> "ndarray":
        if self.ndim == 2:
            return ndarray([list(r) for r in self._data], self.dtype)
        return ndarray(list(self._data), self.dtype)

    def ravel(self) -> "ndarray":
        if self.ndim == 1:
            return self.copy()
        flat = [x for r in self._data for x in r]
        return ndarray(flat, self.dtype)

    def astype(self, dt: Any) -> "ndarray":
        if dt in (int8, int16, int32, int64):
            dt = int
        elif dt in (bool, bool_):
            dt = bool
        return ndarray(self, dt)

    def tolist(self) -> list[Any]:
        if self.ndim == 2:
            return [list(r) for r in self._data]
        return list(self._data)

    def _flat(self) -> list[Any]:
        if self.ndim == 1:
            return self._data
        return [x for r in self._data for x in r]

    def sum(self, axis: int | None = None) -> Any:
        if axis is None:
            return sum(int(x) if isinstance(x, bool) else x for x in self._flat())
        if self.ndim != 2:
            return sum(self._data)
        h, w = self.shape
        if axis == 0:
            return ndarray([sum(int(self._data[r][c]) for r in range(h)) for c in range(w)], int)
        if axis == 1:
            return ndarray([sum(int(self._data[r][c]) for c in range(w)) for r in range(h)], int)
        raise ValueError("invalid axis")

    def mean(self, axis: int | None = None) -> Any:
        if axis is None:
            f = self._flat()
            return (sum(float(x) for x in f) / len(f)) if f else 0.0
        h, w = self.shape
        if axis == 0:
            return ndarray([sum(float(self._data[r][c]) for r in range(h)) / max(1, h) for c in range(w)], float)
        if axis == 1:
            return ndarray([sum(float(self._data[r][c]) for c in range(w)) / max(1, w) for r in range(h)], float)
        raise ValueError("invalid axis")

    def argmax(self) -> int:
        f = self._flat()
        if not f:
            return 0
        best_i, best_v = 0, f[0]
        for i, v in enumerate(f):
            if v > best_v:
                best_i, best_v = i, v
        return best_i

    def _binop(self, other: Any, op: Any, out_dtype: Any = None) -> "ndarray":
        dt = out_dtype or self.dtype
        if isinstance(other, ndarray):
            if self.ndim == 2 and other.ndim == 2:
                return ndarray([[op(a, b) for a, b in zip(r1, r2)] for r1, r2 in zip(self._data, other._data)], dt)
            if self.ndim == 1 and other.ndim == 1:
                return ndarray([op(a, b) for a, b in zip(self._data, other._data)], dt)
            raise ValueError(f"shape mismatch {self.shape} vs {other.shape}")
        if self.ndim == 2:
            return ndarray([[op(a, other) for a in r] for r in self._data], dt)
        return ndarray([op(a, other) for a in self._data], dt)

    def __eq__(self, other: Any) -> "ndarray":  # type: ignore[override]
        return self._binop(other, lambda a, b: a == b, bool)

    def __ne__(self, other: Any) -> "ndarray":  # type: ignore[override]
        return self._binop(other, lambda a, b: a != b, bool)

    def __gt__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a > b, bool)

    def __lt__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a < b, bool)

    def __ge__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a >= b, bool)

    def __le__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a <= b, bool)

    def __and__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: bool(a) and bool(b) if self.dtype is bool else (int(a) & int(b)), self.dtype)

    def __or__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: bool(a) or bool(b) if self.dtype is bool else (int(a) | int(b)), self.dtype)

    def __sub__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a - b, self.dtype)

    def __add__(self, other: Any) -> "ndarray":
        return self._binop(other, lambda a, b: a + b, self.dtype)

    def __invert__(self) -> "ndarray":
        if self.ndim == 2:
            return ndarray([[not bool(x) for x in r] for r in self._data], bool)
        return ndarray([not bool(x) for x in self._data], bool)

    def __getitem__(self, idx: Any) -> Any:
        if isinstance(idx, ndarray) and idx.dtype is bool:
            if self.ndim == 2 and idx.ndim == 2:
                out = [self._data[r][c] for r in range(self.shape[0]) for c in range(self.shape[1]) if idx._data[r][c]]
                return ndarray(out, self.dtype)
            if self.ndim == 1 and idx.ndim == 1:
                out = [self._data[i] for i in range(self.shape[0]) if idx._data[i]]
                return ndarray(out, self.dtype)
        if self.ndim == 1:
            if isinstance(idx, slice):
                return ndarray(self._data[idx], self.dtype)
            return self._data[int(idx)]
        # 2D
        if isinstance(idx, int):
            return ndarray(self._data[idx], self.dtype)
        if isinstance(idx, slice):
            return ndarray(self._data[idx], self.dtype)
        if isinstance(idx, tuple) and len(idx) == 2:
            r_idx, c_idx = idx
            if isinstance(r_idx, int) and isinstance(c_idx, int):
                return self._data[r_idx][c_idx]
            if isinstance(r_idx, int) and isinstance(c_idx, slice):
                return ndarray(self._data[r_idx][c_idx], self.dtype)
            if isinstance(r_idx, slice) and isinstance(c_idx, int):
                rows = self._data[r_idx]
                return ndarray([r[c_idx] for r in rows], self.dtype)
            if isinstance(r_idx, slice) and isinstance(c_idx, slice):
                rows = self._data[r_idx]
                return ndarray([r[c_idx] for r in rows], self.dtype)
        raise IndexError(f"Unsupported index {idx!r}")

    def __setitem__(self, idx: Any, val: Any) -> None:
        if self.ndim == 1:
            if isinstance(idx, slice):
                rng = range(*idx.indices(self.shape[0]))
                vals = val._flat() if isinstance(val, ndarray) else ([val] * len(rng) if not isinstance(val, (list, tuple)) else val)
                for i, v in zip(rng, vals):
                    self._data[i] = self.dtype(v)
            else:
                self._data[int(idx)] = self.dtype(val)
            return
        if isinstance(idx, tuple) and len(idx) == 2:
            r_idx, c_idx = idx
            if isinstance(r_idx, int) and isinstance(c_idx, int):
                self._data[r_idx][c_idx] = self.dtype(val)
                return
            r_rng = [r_idx] if isinstance(r_idx, int) else range(*r_idx.indices(self.shape[0]))
            c_rng = [c_idx] if isinstance(c_idx, int) else range(*c_idx.indices(self.shape[1]))
            if isinstance(val, ndarray):
                vf = val._flat()
                it = iter(vf)
                for r in r_rng:
                    for c in c_rng:
                        self._data[r][c] = self.dtype(next(it))
            else:
                sv = self.dtype(val)
                for r in r_rng:
                    for c in c_rng:
                        self._data[r][c] = sv
            return
        if isinstance(idx, int) and isinstance(val, (ndarray, list, tuple)):
            vals = val._flat() if isinstance(val, ndarray) else list(val)
            self._data[idx] = [self.dtype(v) for v in vals]
            return
        raise IndexError(f"Unsupported setitem index {idx!r}")


def _shape_tuple(shape: Any) -> tuple[int, ...]:
    if isinstance(shape, int):
        return (shape,)
    return tuple(int(x) for x in shape)


def _dt(dtype: Any) -> type:
    if dtype in (bool, bool_):
        return bool
    if dtype is float:
        return float
    return int


def zeros(shape: Any, dtype: Any = int) -> ndarray:
    dt = _dt(dtype)
    shp = _shape_tuple(shape)
    z = dt(0)
    if len(shp) == 1:
        return ndarray([z] * shp[0], dt)
    return ndarray([[z] * shp[1] for _ in range(shp[0])], dt)


def ones(shape: Any, dtype: Any = int) -> ndarray:
    dt = _dt(dtype)
    shp = _shape_tuple(shape)
    o = dt(1)
    if len(shp) == 1:
        return ndarray([o] * shp[0], dt)
    return ndarray([[o] * shp[1] for _ in range(shp[0])], dt)


def full(shape: Any, fill_value: Any, dtype: Any = None) -> ndarray:
    dt = _dt(dtype or _infer_dtype(fill_value))
    shp = _shape_tuple(shape)
    v = dt(fill_value)
    if len(shp) == 1:
        return ndarray([v] * shp[0], dt)
    return ndarray([[v] * shp[1] for _ in range(shp[0])], dt)


def empty(shape: Any, dtype: Any = int) -> ndarray:
    return zeros(shape, dtype=dtype)


def zeros_like(a: ndarray, dtype: Any = None) -> ndarray:
    return zeros(a.shape, dtype=dtype or a.dtype)


def asarray(a: Any, dtype: Any = None) -> ndarray:
    return ndarray(a, dtype=_dt(dtype) if dtype is not None else None)


def array_equal(a: Any, b: Any) -> bool:
    aa, bb = asarray(a), asarray(b)
    return aa.shape == bb.shape and aa._data == bb._data


def count_nonzero(a: Any) -> int:
    aa = asarray(a)
    return sum(1 for x in aa._flat() if bool(x))


def any(a: Any) -> bool:  # noqa: A001
    aa = asarray(a)
    return __builtins__["any"](bool(x) for x in aa._flat()) if isinstance(__builtins__, dict) else __import__("builtins").any(bool(x) for x in aa._flat())


def all(a: Any) -> bool:  # noqa: A001
    aa = asarray(a)
    return __import__("builtins").all(bool(x) for x in aa._flat())


def sum(a: Any, axis: int | None = None) -> Any:  # noqa: A001
    return asarray(a).sum(axis=axis)


def mean(a: Any, axis: int | None = None) -> Any:
    return asarray(a).mean(axis=axis)


def max(a: Any) -> Any:  # noqa: A001
    f = asarray(a)._flat()
    return __import__("builtins").max(f)


def abs(a: Any) -> ndarray:  # noqa: A001
    aa = asarray(a)
    if aa.ndim == 2:
        return ndarray([[__import__("builtins").abs(x) for x in r] for r in aa._data], aa.dtype)
    return ndarray([__import__("builtins").abs(x) for x in aa._data], aa.dtype)


def sign(a: Any) -> ndarray:
    aa = asarray(a)
    def _s(x: Any) -> int:
        return 1 if x > 0 else (-1 if x < 0 else 0)
    if aa.ndim == 2:
        return ndarray([[_s(x) for x in r] for r in aa._data], int)
    return ndarray([_s(x) for x in aa._data], int)


def clip(a: Any, lo: int, hi: int) -> ndarray:
    aa = asarray(a)
    def _c(x: int) -> int:
        return lo if x < lo else (hi if x > hi else x)
    if aa.ndim == 2:
        return ndarray([[_c(int(x)) for x in r] for r in aa._data], int)
    return ndarray([_c(int(x)) for x in aa._data], int)


def argmax(a: Any) -> int:
    return asarray(a).argmax()


def hypot(dx: float, dy: float) -> float:
    return math.hypot(dx, dy)


def bincount(a: Any, minlength: int = 0) -> ndarray:
    f = [int(x) for x in asarray(a)._flat()]
    mx = __import__("builtins").max([minlength - 1] + f) if f else (minlength - 1)
    out = [0] * (mx + 1)
    for v in f:
        if v >= 0:
            out[v] += 1
    return ndarray(out, int)


def unique(a: Any, return_counts: bool = False) -> Any:
    counts: dict[Any, int] = {}
    for x in asarray(a)._flat():
        counts[x] = counts.get(x, 0) + 1
    vals = sorted(counts.keys())
    if return_counts:
        return ndarray(vals, int), ndarray([counts[v] for v in vals], int)
    return ndarray(vals, int)


def nonzero(a: Any) -> tuple[ndarray, ...]:
    aa = asarray(a)
    if aa.ndim == 1:
        return (ndarray([i for i, x in enumerate(aa._data) if bool(x)], int),)
    ys, xs = [], []
    h, w = aa.shape
    for r in range(h):
        row = aa._data[r]
        for c in range(w):
            if row[c]:
                ys.append(r)
                xs.append(c)
    return ndarray(ys, int), ndarray(xs, int)


def where(cond: Any) -> tuple[ndarray, ...]:
    return nonzero(cond)


def argwhere(a: Any) -> ndarray:
    aa = asarray(a)
    if aa.ndim == 1:
        return ndarray([[i] for i, x in enumerate(aa._data) if bool(x)], int)
    pts = [[r, c] for r in range(aa.shape[0]) for c in range(aa.shape[1]) if aa._data[r][c]]
    return ndarray(pts, int)


def diff(a: Any) -> ndarray:
    aa = asarray(a)
    if aa.ndim == 1:
        return ndarray([aa._data[i + 1] - aa._data[i] for i in range(len(aa._data) - 1)], aa.dtype)
    return ndarray([[r[i + 1] - r[i] for i in range(len(r) - 1)] for r in aa._data], aa.dtype)


def rot90(a: Any, k: int = 1) -> ndarray:
    aa = asarray(a)
    g = [list(r) for r in aa._data]
    for _ in range(k % 4):
        h, w = len(g), len(g[0]) if g else 0
        g = [[g[r][w - 1 - c] for r in range(h)] for c in range(w)]
    return ndarray(g, aa.dtype)


def fliplr(a: Any) -> ndarray:
    aa = asarray(a)
    return ndarray([list(reversed(r)) for r in aa._data], aa.dtype)


def flipud(a: Any) -> ndarray:
    aa = asarray(a)
    return ndarray(list(reversed([list(r) for r in aa._data])), aa.dtype)


def concatenate(seq: Sequence[Any]) -> ndarray:
    out: list[Any] = []
    for s in seq:
        out.extend(asarray(s)._flat())
    return ndarray(out, int)


def pad(a: Any, pad_width: int, constant_values: int = 0) -> ndarray:
    aa = asarray(a)
    p = int(pad_width)
    v = aa.dtype(constant_values)
    h, w = aa.shape
    nw = w + 2 * p
    rows = [[v] * nw for _ in range(p)]
    for r in aa._data:
        rows.append([v] * p + list(r) + [v] * p)
    rows.extend([[v] * nw for _ in range(p)])
    return ndarray(rows, aa.dtype)


def isin(a: Any, test_elements: Iterable[Any]) -> ndarray:
    s = set(test_elements)
    aa = asarray(a)
    if aa.ndim == 2:
        return ndarray([[x in s for x in r] for r in aa._data], bool)
    return ndarray([x in s for x in aa._data], bool)
