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
    r"\b(Registering [A-Za-z ]{1,50}|Sending Runtime(?: Unavailable)?|Sending runtime to plugins): "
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

# Vanilla 1.21.1 /tick query output. Each percentile describes the server's
# own rolling sample, not the distribution of all ticks during the benchmark.
TICK_QUERY = (r"Average time per tick: ([0-9]+(?:\.[0-9]+)?)ms"
              r"[\s\S]{0,500}?Percentiles: P50: ([0-9]+(?:\.[0-9]+)?)ms "
              r"P95: ([0-9]+(?:\.[0-9]+)?)ms P99: ([0-9]+(?:\.[0-9]+)?)ms, sample: (\d+)")

def tick_query(match):
    mean, p50, p95, p99, count = match.groups()
    return {"mean_mspt": float(mean), "p50_mspt": float(p50),
            "p95_mspt": float(p95), "p99_mspt": float(p99), "sample_ticks": int(count)}

def terrain_waypoints(x, z):
    """Disjoint terrain regions even at the maximum supported view distance 12."""
    x, z = math.floor(x), math.floor(z)
    return [(x + 768, z), (x + 768, z + 768), (x, z + 768)]

_JEI_STAGE = re.compile(
    r"\b(Starting JEI|Building ingredient filter|Building ingredient list|Starting JEI GUI) took "
    r"([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?) "
    r"(nanoseconds|microseconds|milliseconds|seconds|minutes|hours|days)\s*$", re.M)

def jei_startup(text):
    """Retain all completed phase timings and plugin errors, including reloads."""
    return {"stages": [{"name": stage, "ms": round(float(value) * _SECONDS[unit] * 1000, 3)}
                       for stage, value, unit in _JEI_STAGE.findall(text)],
            "plugin_errors": re.findall(r"Caught an error from mod plugin: ([^\r\n]+)", text)}

def readiness(ticks, legs, server_freezes, client_freezes, jei):
    """Conservative proposed release evidence; never promote a boot-only pass."""
    reasons = []
    if len(legs) != 3 or not all(leg.get("ready") for leg in legs):
        reasons.append("three terrain waypoints were not completed")
    for phase in ("terrain_1", "terrain_2", "terrain_3", "settled"):
        rows = [row for row in ticks if row["phase"] == phase and row["sample_ticks"] > 0]
        if len(rows) < 3:
            reasons.append(f"{phase}: fewer than three tick samples")
        elif phase == "settled" and any(row["mean_mspt"] > 50 or row["p95_mspt"] > 100 for row in rows):
            reasons.append("settled server exceeded 50 ms mean or 100 ms P95")
        elif phase.startswith("terrain_") and any(row["mean_mspt"] > 100 or row["p95_mspt"] > 250 for row in rows):
            reasons.append(f"{phase}: exceeded 100 ms mean or 250 ms P95 during terrain loading")
    for summary, side, target in ((server_freezes, "server", "world"),
                                  (client_freezes, "client", "game window")):
        if summary is None:
            reasons.append(f"{side}: freeze recorder evidence missing")
            continue
        chosen = summary["targets"][target]
        if chosen["unfinished"] or chosen["completed"]["count"] or summary["whole_game_pauses"]["count"]:
            reasons.append(f"{side}: freeze recorder observed a pause of at least five seconds")
    if not jei or not any(row["name"] == "Starting JEI" for row in jei["stages"]):
        reasons.append("JEI startup completion missing")
    elif jei["plugin_errors"]:
        reasons.append("JEI plugin registration errors")
    return {"passed": not reasons, "reasons": reasons}

def client_gc_flags(collector, fast_start):
    if collector == "g1":
        return ["-XX:+UseG1GC"]
    if collector == "parallel":
        # Preserve the short CI configuration; do not force young generation
        # sizing when using G1's adaptive sizing for an actual benchmark.
        return [*fast_start, "-XX:NewRatio=5"]
    raise ValueError(f"Unknown collector: {collector}")

def allocation_summary(text):
    """Recorder's interval samples, not a continuous measurement or RSS."""
    samples = [tuple(map(int, m)) for m in re.findall(
        r"Memory (\d+) of (\d+) MB used, collecting took [^,]+, allocating (\d+) MB/s", text)]
    return {"samples": len(samples),
            "peak_sampled_heap_mb": max((used for used, _, _ in samples), default=None),
            "allocation_mb_per_s": {key.removesuffix("_ms"): value for key, value in
                                    latency_summary([rate for _, _, rate in samples]).items()}}
