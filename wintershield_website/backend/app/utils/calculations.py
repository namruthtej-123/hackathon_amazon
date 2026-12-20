from __future__ import annotations

import math

Z_P90 = 1.2815515655446004  # standard normal 90th percentile


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def sigma_from_p90(pred: float, p90: float, floor: float) -> float:
    """Gaussian sigma implied by the P90 quantile model: sigma = (P90 - mean) / z90."""
    return max((p90 - pred) / Z_P90, floor)


def polyline_point_at(points: list[list[float]], frac: float) -> tuple[float, float]:
    """Position at fraction `frac` of cumulative length along a [lat, lon] polyline."""
    if len(points) == 1:
        return points[0][0], points[0][1]
    seg = [haversine_km(*points[i], *points[i + 1]) for i in range(len(points) - 1)]
    total = sum(seg)
    if total <= 0:
        return points[0][0], points[0][1]
    target = min(max(frac, 0.0), 1.0) * total
    acc = 0.0
    for i, d in enumerate(seg):
        if acc + d >= target and d > 0:
            f = (target - acc) / d
            a, b = points[i], points[i + 1]
            return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        acc += d
    return points[-1][0], points[-1][1]


def great_circle_points(lat1: float, lon1: float, lat2: float, lon2: float, n: int = 12) -> list[list[float]]:
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    d = 2 * math.asin(math.sqrt(math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin((l2 - l1) / 2) ** 2))
    if d == 0:
        return [[lat1, lon1], [lat2, lon2]]
    out = []
    for i in range(n + 1):
        f = i / n
        a = math.sin((1 - f) * d) / math.sin(d)
        b = math.sin(f * d) / math.sin(d)
        x = a * math.cos(p1) * math.cos(l1) + b * math.cos(p2) * math.cos(l2)
        y = a * math.cos(p1) * math.sin(l1) + b * math.cos(p2) * math.sin(l2)
        z = a * math.sin(p1) + b * math.sin(p2)
        out.append([math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))])
    return out
