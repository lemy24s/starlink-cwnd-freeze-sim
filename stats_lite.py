"""Phân bố Student t viết bằng NumPy, 
dùng cho khoảng tin cậy 95% (3.22) và t-test theo cặp.
"""
import math
import numpy as np


def _pdf(x, df):
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    return c * (1 + x * x / df) ** (-(df + 1) / 2)


def t_sf(t, df, n=4001):
    """P(T > t) với t >= 0: tích phân phần đuôi, đổi biến x = t/s, s thuộc (0, 1]."""
    t = abs(float(t))
    if t == 0:
        return 0.5
    s = np.linspace(1e-12, 1.0, n)
    f = _pdf(t / s, df) * t / s ** 2
    h = s[1] - s[0]
    return float(h / 3 * (f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()))


def t_ppf(q, df):
    """Phân vị q (0,5 < q < 1) của phân bố Student, tìm bằng chia đôi."""
    lo, hi = 0.0, 100.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if 1 - t_sf(mid, df) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ttest_rel_p(a, b):
    """p-value hai phía của t-test theo cặp."""
    d = np.asarray(a, float) - np.asarray(b, float)
    n = len(d)
    sd = d.std(ddof=1)
    if sd == 0:
        return 1.0 if d.mean() == 0 else 0.0
    t = d.mean() / (sd / math.sqrt(n))
    return min(1.0, 2 * t_sf(t, n - 1))
