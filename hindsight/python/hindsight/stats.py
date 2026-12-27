"""The numbers that say whether a result is worth believing."""
import math
from statistics import NormalDist

import numpy as np


def yearly(returns):
    growth = float(np.prod(1 + np.asarray(returns)))
    return growth ** (12 / len(returns)) - 1 if growth > 0 else -1.0


def t_stat(x, lags=3):
    """How far an average is from zero in standard errors, allowing for months that resemble their neighbours (Newey-West)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 24:
        return math.nan
    d = x - x.mean()
    s = d @ d / n + sum(2 * (1 - k / (lags + 1)) * (d[k:] @ d[:-k]) / n for k in range(1, lags + 1))
    return x.mean() / math.sqrt(s / n) if s > 0 else math.nan


def luckiest(n):
    """The t-stat you'd expect from the best of n ideas that do nothing at all."""
    if n < 2:
        return 0.0
    z = NormalDist().inv_cdf
    return (1 - 0.5772) * z(1 - 1 / n) + 0.5772 * z(1 - 1 / (n * math.e))
