"""Compare datapack load errors in a game log with a reviewed baseline; new errors fail."""
import argparse
import os
import pathlib
import re

ANSI = re.compile(r"\x1b\[[0-9;]*m")
PATTERNS = [
    ("element", re.compile(r"Couldn't parse element ResourceKey\[minecraft:root / ([^\]]+)\]:(\S+)")),
    ("advancement", re.compile(r"Parsing error loading custom advancement ([a-z0-9_.-]+:[a-z0-9_./-]+)")),
    ("recipe", re.compile(r"Parsing error loading recipe ([a-z0-9_.-]+:[a-z0-9_./-]+)")),
    ("datafile", re.compile(r"Couldn't parse data file (\S+) from")),
    ("tag", re.compile(r"Couldn't load tag (\S+)")),
    ("taglist", re.compile(r"Couldn't read tag list (\S+) from \S+ in data pack (\S+)")),
    ("datamap", re.compile(r"Object with ID (\S+) specified in data map for registry (\S+)")),
]
# Proves the log got as far as loading data, so an early crash cannot look clean.
LOADED = re.compile(r"Loaded \d+ (recipes|advancements)")


def signatures(text):
    found = set()
    for line in text.splitlines():
        line = ANSI.sub("", line)
        for kind, pattern in PATTERNS:
            match = pattern.search(line)
            if match:
                found.add(" ".join((kind, *match.groups())))
                break
    return found


def check_loader(text, expected):
    versions = set(re.findall(r"NeoForge mod loading, version ([0-9.]+[0-9])", text))
    if versions != {expected}:
        raise SystemExit(f"Log ran NeoForge {sorted(versions) or 'unknown'}, manifest pins {expected}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("log", type=pathlib.Path)
    p.add_argument("--baseline", type=pathlib.Path, required=True)
    p.add_argument("--loader", help="Required NeoForge version")
    p.add_argument("--update", action="store_true", help="Rewrite the baseline from this log; review the diff")
    a = p.parse_args()
    text = a.log.read_text(encoding="utf-8", errors="replace")
    if not LOADED.search(text):
        raise SystemExit("Log never finished loading data; nothing was checked")
    if a.loader:
        check_loader(text, a.loader)
    found = signatures(text)
    if a.update:
        a.baseline.parent.mkdir(parents=True, exist_ok=True)
        a.baseline.write_text("".join(f"{s}\n" for s in sorted(found)), encoding="utf-8")
        return
    known = set(a.baseline.read_text(encoding="utf-8").splitlines())
    new, gone = sorted(found - known), sorted(known - found)
    report = [f"{a.log.name}: {len(found)} data errors, {len(new)} new, {len(gone)} no longer seen"]
    report += [f"- NEW {s}" for s in new] + [f"- gone {s}" for s in gone]
    print("\n".join(report))
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n".join(report) + "\n")
    if new:
        raise SystemExit(f"{len(new)} new data errors")


if __name__ == "__main__":
    main()
