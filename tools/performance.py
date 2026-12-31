"""Small, dependency-free measurements for an opt-in disposable server/client join.

Console round-trip time is not MSPT. GC peaks are sampled at collection boundaries,
not process RSS or the maximum live heap. Never claim FPS from the headless client.
"""
import math
import re


def latency_summary(samples):
    values = sorted(samples)
    if not values:
        return {"count": 0, "p50_ms": None, "p95_ms": None, "p99_ms": None, "max_ms": None}
    def percentile(p):
        return round(values[math.ceil(p * len(values)) - 1], 2)
    return {"count": len(values), "p50_ms": percentile(.50), "p95_ms": percentile(.95),
            "p99_ms": percentile(.99), "max_ms": round(values[-1], 2)}


def gc_summary(text):
    pauses = [float(x) for x in re.findall(r"\bPause .*? ([0-9.]+)ms\s*$", text, re.M)]
    heaps = [(int(a), int(b)) for a, b in re.findall(r"\bPause .*?(\d+)M->(\d+)M\(", text)]
    return {"pauses": latency_summary(pauses), "pause_total_ms": round(sum(pauses), 2),
            "largest_before_gc_mib": max((a for a, _ in heaps), default=None),
            "largest_after_gc_mib": max((b for _, b in heaps), default=None)}


def stalls(text):
    # 'Can't keep up' reports accumulated lag, not one individual tick.
    lag = [int(x) for x in re.findall(r"Can't keep up!.*?Running (\d+)ms", text)]
    return {"warnings": len(lag), "max_reported_lag_ms": max(lag, default=None)}
