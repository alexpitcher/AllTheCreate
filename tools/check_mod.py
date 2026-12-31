"""Read a candidate JAR's metadata and compare it with the pinned pack. Nothing in a JAR is executed.

    python tools/check_mod.py https://cdn.modrinth.com/data/<project>/versions/<version>/<file>.jar
    python tools/check_mod.py path/to/local.jar

A clean result means the declared dependencies fit, not that the mod works.
"""
import argparse
import concurrent.futures
import io
import json
import pathlib
import re
import sys
import tomllib
import urllib.parse
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CACHE = ROOT / ".combined" / "jar-cache"
HEADERS = {"User-Agent": "alexpitcher/AllTheCreate (mod check)"}
RANK = {"alpha": -5, "beta": -4, "milestone": -3, "rc": -2, "snapshot": -1, "": 0, "final": 0, "ga": 0, "sp": 1}


def version_key(text):
    """Close to Maven's ordering, which NeoForge uses. Trailing zeros are insignificant."""
    parts = []
    for token in re.findall(r"\d+|[a-z]+", text.lower().split("+")[0]):
        if token.isdigit():
            parts.append((2, int(token)))
            continue
        while parts and parts[-1] == (2, 0):
            parts.pop()
        parts.append((1, RANK.get(token, 2), token))
    end = (1, 0, "")
    while parts and parts[-1] in ((2, 0), end):
        parts.pop()
    return parts + [end] * (16 - len(parts))


def in_range(version, spec):
    """Maven version range. A bare version is a soft requirement, so anything satisfies it."""
    spec = (spec or "").strip()
    if not spec or spec[0] not in "[(":
        return True
    value = version_key(version)
    for low_mark, body, high_mark in re.findall(r"([\[(])([^\[\]()]*)([\])])", spec):
        if "," not in body:
            if value == version_key(body):
                return True
            continue
        low, high = (s.strip() for s in body.split(",", 1))
        if low and (value < version_key(low) or (low_mark == "(" and value == version_key(low))):
            continue
        if high and (value > version_key(high) or (high_mark == ")" and value == version_key(high))):
            continue
        return True
    return False


def inspect(data, depth=0):
    """Return (mods, dependencies, other_loaders) for a JAR, including jar-in-jar libraries."""
    mods, deps, other = {}, [], set()
    with zipfile.ZipFile(io.BytesIO(data)) as jar:
        names = set(jar.namelist())
        if "META-INF/neoforge.mods.toml" in names:
            meta = tomllib.loads(jar.read("META-INF/neoforge.mods.toml").decode("utf-8-sig"))
            jar_version = None
            if "META-INF/MANIFEST.MF" in names:
                found = re.search(r"^Implementation-Version:\s*(\S+)", jar.read("META-INF/MANIFEST.MF").decode("utf-8", "replace"), re.M)
                jar_version = found and found.group(1)
            for mod in meta.get("mods", []):
                version = str(mod.get("version", "1"))
                mods[mod["modId"]] = jar_version or "?" if "${" in version else version
            for owner, rows in meta.get("dependencies", {}).items():
                for row in rows:
                    kind = str(row.get("type", "required" if row.get("mandatory", True) else "optional")).lower()
                    deps.append({"owner": owner, "mod": row["modId"], "type": kind,
                                 "range": row.get("versionRange", ""), "nested": depth > 0})
        else:
            other |= {label for path, label in (("META-INF/mods.toml", "Forge"), ("fabric.mod.json", "Fabric"), ("quilt.mod.json", "Quilt")) if path in names}
        for name in sorted(names):
            if depth < 3 and name.startswith("META-INF/jarjar/") and name.endswith(".jar"):
                inner_mods, inner_deps, _ = inspect(jar.read(name), depth + 1)
                for mod, version in inner_mods.items():
                    mods.setdefault(mod, version)
                deps.extend(inner_deps)
    return mods, deps, other


OLD_FOLDER = re.compile(r"data/[^/]+/(loot_tables|recipes|advancements|predicates|item_modifiers|structures|functions|"
                        r"tags/(?:items|blocks|fluids|entity_types|game_events|functions))/.+\.\w+$")


def unread_data(data):
    """Files in folders that Minecraft 1.21 renamed. It skips them without a word in the log, so a copy
    in the new folder must exist. Returns {old folder: number of files without one}."""
    with zipfile.ZipFile(io.BytesIO(data)) as jar:
        names = set(jar.namelist())
    found = {}
    for name in names:
        match = OLD_FOLDER.match(name)
        if match:
            old = match[1]
            new = "tags/entity_type" if old == "tags/entity_types" else old[:-1]
            if name.replace(f"/{old}/", f"/{new}/", 1) not in names:
                found[old] = found.get(old, 0) + 1
    return dict(sorted(found.items()))


def download(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "cdn.modrinth.com" or not parsed.path.endswith(".jar"):
        raise ValueError("Only JARs from cdn.modrinth.com are downloaded: " + url)
    path = CACHE / "/".join(urllib.parse.unquote(p) for p in parsed.path.split("/")[-4:]).replace("/", "_")
    if not path.is_file():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=120) as response:
            data = response.read()
        path.with_suffix(".partial").write_bytes(data)
        path.with_suffix(".partial").replace(path)
    return path.read_bytes()


def pinned_records():
    combined = json.loads((ROOT / "combined.json").read_text())
    lock = json.loads((ROOT / "lock.json").read_text())
    projects = {r["project"]: r for r in combined}
    for rows in lock["profiles"].values():
        for row in rows:
            projects.setdefault(row["project"], row)
    return list(projects.values())


def installed_mods():
    """Mod IDs and versions from every Modrinth pin. CurseForge files need a key, so they are not covered."""
    found = {"minecraft": "", "neoforge": ""}
    manifest = json.loads((ROOT / "manifest.json").read_text())
    found.update(minecraft=manifest["minecraft"], neoforge=manifest["neoforge"])
    failed = []

    def one(record):
        try:
            return record["slug"], inspect(download(record["url"]))[0]
        except (OSError, ValueError, zipfile.BadZipFile, tomllib.TOMLDecodeError) as exc:
            failed.append(f"{record['slug']} ({type(exc).__name__})")
            return record["slug"], {}

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for _, mods in pool.map(one, pinned_records()):
            found.update(mods)
    return found, failed


def judge(mods, deps, other, installed):
    """Return (verdict, lines)."""
    lines, problems = [], []
    if not mods:
        return "not-neoforge", ["No neoforge.mods.toml" + (f"; built for {', '.join(sorted(other))}" if other else " (datapack, library or resource pack?)")]
    lines.append("Mod IDs: " + ", ".join(f"{m} {v}" for m, v in sorted(mods.items())))
    present = [m for m in mods if m in installed]
    if present:
        lines.append("Already in the pack (by mod ID): " + ", ".join(f"{m} {installed[m]}" for m in present))
    for dep in deps:
        have = installed.get(dep["mod"], mods.get(dep["mod"]))
        label = f"{dep['owner']} -> {dep['mod']} {dep['range'] or 'any'}"
        if dep["type"] == "required":
            if have is None:
                problems.append("MISSING  " + label)
            elif have != "?" and not in_range(have, dep["range"]):
                if dep["mod"] == "minecraft":
                    # Some pins the pack already runs (JEI, Iris) declare ranges that end before 1.21.1.
                    lines.append(f"NOTE     {label} (pack has {have}); trial it rather than rejecting it")
                    continue
                problems.append(f"RANGE    {label} (pack has {have})")
        elif dep["type"] == "incompatible" and have is not None and in_range(have, dep["range"]):
            problems.append(f"CONFLICT {label} (pack has {have})")
    lines.extend(problems)
    return ("alias" if present else "needs-work" if problems else "deps-ok"), lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("targets", nargs="+", help="cdn.modrinth.com JAR URL or local JAR path")
    args = parser.parse_args(argv)
    installed, failed = installed_mods()
    if failed:
        print("WARNING: could not read these pins, so MISSING results may be wrong:", ", ".join(failed))
    status = 0
    for target in args.targets:
        try:
            data = download(target) if target.startswith("https://") else pathlib.Path(target).read_bytes()
            verdict, lines = judge(*inspect(data), installed)
            lines += [f"UNREAD   {count} files in data/*/{folder}, which Minecraft 1.21 ignores silently. Look for blocks "
                      "without drops, missing recipes and empty tags" for folder, count in unread_data(data).items()]
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, tomllib.TOMLDecodeError) as exc:
            verdict, lines, status = "error", [f"{type(exc).__name__}: {exc}"], 1
        print(f"\n== {target.rsplit('/', 1)[-1]}: {verdict}")
        print("\n".join("   " + line for line in lines))
    print("\nMISSING may be a mod pinned from CurseForge or GitHub (curseforge.json, extras.json): those are not read.")
    return status


if __name__ == "__main__":
    sys.exit(main())
