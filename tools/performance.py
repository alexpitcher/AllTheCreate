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


# JEI's own timer logs completed plugin callbacks taking more than 10 ms.
_JEI_TIME = re.compile(
    r"\b(Registering [A-Za-z ]{1,50}|Sending runtime to plugins): "
    r"([a-z0-9_.-]+:[a-z0-9_./-]+) took "
    r"([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?) "
    r"(nanoseconds|microseconds|milliseconds|seconds|minutes|hours|days)\s*$", re.M)
_SECONDS = {"nanoseconds": 1e-9, "microseconds": 1e-6, "milliseconds": 1e-3,
            "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}


def jei_timings(text):
    """Completed logged callbacks, not exclusive CPU time or all plugins."""
    rows = [{"phase": phase, "plugin": plugin,
             "ms": round(float(value) * _SECONDS[unit] * 1000, 3)}
            for phase, plugin, value, unit in _JEI_TIME.findall(text)]
    return sorted(rows, key=lambda row: row["ms"], reverse=True)


def freeze_summary(text):
    """Recorder responsiveness, not individual tick durations. Retain unfinished freezes."""
    active = {}
    completed = {}
    whole = []
    for line in text.splitlines():
        match = re.search(r"\b(START|END) the (world|game window) (?:has not answered|did not answer) for (\d+(?:\.\d+)?)s\s*$", line)
        if match:
            event, target, value = match.groups()
            if event == "START":
                active[target] = active.get(target, 0) + 1
            else:
                completed.setdefault(target, []).append(float(value) * 1000)
                active[target] = max(0, active.get(target, 0) - 1)
        match = re.search(r"\bEverything in the game stood still for (\d+(?:\.\d+)?)s,", line)
        if match:
            whole.append(float(match[1]) * 1000)
    return {"targets": {target: {"completed": latency_summary(completed.get(target, [])),
                                  "unfinished": active.get(target, 0)}
                        for target in ("world", "game window")},
            "whole_game_pauses": latency_summary(whole)}
