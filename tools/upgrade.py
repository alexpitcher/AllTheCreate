"""Upgrade a disposable synthetic world from old pins to candidate pins, then roll it back.

1. The old server generates a new world and builds the fixture. It is stopped and backed up.
2. A copy of that world starts twice on the candidate server. Its files are compared with the backup.
3. The backup is restored and started on the old server again. That is the only rollback: never start
   an upgraded world with older mods.

Both server folders must already hold run.sh, libraries/ and mods/. Never point this at a real world.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import tarfile
import time

import inventory
import overlay
import smoke
import worldscan

SEED = 431902
MEMORY = "-Xmx8G"  # The whole pack needs more than a smoke test does. The last -Xmx counts.
# A block of these mods placed by command removes itself at the next load, on any version.
UNPLACEABLE = {"mts"}
VILLAGE = (192, 192)
VILLAGE_COMMAND = f"place structure minecraft:village_plains {VILLAGE[0]} 100 {VILLAGE[1]}"
# Messages that mean saved content could not be read back.
LOAD_ERRORS = re.compile(r"Unknown registry key|Unknown block|Unrecognized|Missing mappings|missing registry|"
                         r"Recoverable errors when loading|Skipping Entity|Skipping BlockEntity|"
                         r"Failed to load (block entity|entity|chunk)|Exception loading blockstate|"
                         r"Tried to load invalid item|Couldn't load chunk", re.I)


def command(number, text):
    """Run a command that may be refused by the game, and wait until the server has handled it."""
    marker = f"ATC_FIXTURE_{number}"
    return {"name": text.split()[0], "phase": "restart", "command": f"{text}\nsay {marker}",
            "expect": rf"\[Server\] {marker}$"}


COLONY = "UpgradeColony"
HAS_COLONY = {"name": "the colony is there", "phase": "restart", "command": "autocolony list", "expect": f"'{COLONY}'"}


def checks(commands):
    out = [command(i, c) for i, c in enumerate(commands)]
    for c in out:
        if c["command"].startswith(VILLAGE_COMMAND):
            # The forced chunks arrive a few ticks later: ask until the game has placed it.
            c.update(command=VILLAGE_COMMAND, expect="Generated structure", repeat=True)
    return out


def samples(game, registry, per_mod):
    """A few ids from every mod, so that removing any mod shows up as a loss."""
    found = {}
    path = inventory.dump_file(game, f"minecraft:{registry}")
    for name in sorted(set(re.findall(r"\b([a-z0-9_.-]+:[a-z0-9_./-]+)\b", path.read_text(encoding="utf-8")))):
        namespace = name.split(":")[0]
        if name != f"minecraft:{registry}" and len(found.setdefault(namespace, [])) < per_mod:
            found[namespace].append(name)
    return [name for namespace in sorted(found) for name in found[namespace]]


def fixture(items, blocks):
    """Console commands that build the content an upgrade must keep."""
    out = [
        # Nothing may change the world by itself between the backup and the comparison.
        "gamerule randomTickSpeed 0", "gamerule doMobSpawning false", "gamerule doDaylightCycle false",
        "gamerule doWeatherCycle false", "gamerule mobGriefing false", "gamerule doFireTick false",
        # A generated village in natural terrain.
        f"forceload add {VILLAGE[0] - 96} {VILLAGE[1] - 96} {VILLAGE[0] + 96} {VILLAGE[1] + 96}",
        VILLAGE_COMMAND,
        # A small colony, founded on the ground under the platform.
        f"execute positioned 16 0 16 run autocolony spawnat {COLONY}",
        "fill 0 199 0 31 199 31 minecraft:smooth_stone",
        # Rail: a straight line, which Create records in its own track save data.
        "fill 1 200 1 30 200 1 create:track[shape=xo]",
        # A powered millstone holding input and output.
        "setblock 2 200 5 create:creative_motor[facing=up]", "setblock 2 201 5 create:millstone",
        'setblock 2 202 5 minecraft:hopper{Items:[{Slot:0b,id:"minecraft:wheat",count:16}]}',
        # Fluids.
        "setblock 5 200 5 create:basin",
        'data merge block 5 200 5 {InputTanks:[{TankContent:{Fluid:{id:"minecraft:water",amount:700}},Level:{}},'
        '{TankContent:{Fluid:{id:"create:honey",amount:500}},Level:{}}]}',
        "setblock 8 200 5 create:fluid_tank",
        # A moving contraption: a rope pulley slowly lowering a block for a very long way.
        "setblock 12 220 5 create:rope_pulley[axis=x]", "setblock 12 219 5 create:andesite_casing",
        "setblock 11 220 5 create:creative_motor[facing=east]{ScrollValue:1}",
        # Villagers with something to lose.
        "fill 18 199 18 22 203 22 minecraft:glass hollow",
        'summon minecraft:villager 20 201 20 {PersistenceRequired:1b,Inventory:[{id:"minecraft:emerald",count:7}],'
        'VillagerData:{profession:"minecraft:librarian",level:3,type:"minecraft:plains"}}',
    ]
    # One chest slot and one placed block for each sampled id. The game refuses some, which is fine:
    # only what it really saved is compared.
    for i, name in enumerate(items):
        chest, slot = divmod(i, 27)
        x, z = 1 + 2 * (chest % 14), 9 + 2 * (chest // 14)
        if slot == 0:
            out.append(f"setblock {x} 200 {z} minecraft:chest")
        out.append(f"item replace block {x} 200 {z} container.{slot} with {name}")
    for i, name in enumerate(blocks):
        layer, place = divmod(i, 14 * 14)
        x, z = 1 + 2 * (place % 14), 1 + 2 * (place // 14)
        out.append(f"setblock {x} {232 + 4 * layer} {z} {name}")
    out.append("tick sprint 200")
    return out


class Run:
    def __init__(self, work):
        self.work, self.logs, self.timings = work, work / "logs", {}
        self.logs.mkdir(parents=True)

    def game(self, name, template, overrides, carry=None):
        """A server folder of its own, sharing the template's read-only parts."""
        game = self.work / name
        game.mkdir()
        for part in ("run.sh", "libraries", "mods"):
            os.symlink((template / part).resolve(), game / part)
        if carry:
            # A real upgrade keeps the server's settings and world.
            for part in ("world", "config", "defaultconfigs"):
                if (carry / part).is_dir():
                    shutil.copytree(carry / part, game / part)
            # Our datapacks come with the pack version, not with the world.
            shutil.rmtree(game / "world" / "datapacks", ignore_errors=True)
        smoke.configure(game, SEED)
        with (game / "user_jvm_args.txt").open("a") as f:
            f.write(MEMORY + "\n")
        # Older refs kept our datapacks here. Newer ones carry them in atccompat.
        for folder, target in (("config", "config"), ("defaultconfigs", "defaultconfigs"),
                               ("datapacks", "world/datapacks")):
            source = overrides / folder
            if source.is_dir():
                shutil.copytree(source, game / target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".gitkeep"))
        return game

    def boot(self, label, game, phase, checks, dump=False):
        began = time.monotonic()
        try:
            smoke.run_server(game, phase, checks, dump)
        finally:
            self.timings[label] = round(time.monotonic() - began, 1)
            log = game / f"smoke-{phase}.log"
            if log.is_file():
                shutil.copy(log, self.logs / f"{label}.log")

    def errors(self, label):
        text = (self.logs / f"{label}.log").read_text(encoding="utf-8", errors="replace")
        # Without the time and thread, so that the same message compares equal between starts.
        return {re.sub(r"^(\[[^]]*\] ){1,2}", "", line)[:300] for line in text.splitlines() if LOAD_ERRORS.search(line)}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def backup(game, archive):
    with tarfile.open(archive, "w:gz", compresslevel=3) as tar:
        for part in ("world", "config", "defaultconfigs"):
            if (game / part).is_dir():
                tar.add(game / part, arcname=part)
    return digest(archive)


def restore(archive, expected, folder):
    if digest(archive) != expected:
        raise ValueError("The backup changed since it was made")
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter="data")


def size(folder):
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file() and not p.is_symlink())


def registry_ids(game):
    return {r.split(":")[1]: set(re.findall(r"\b[a-z0-9_.-]+:[a-z0-9_./-]+\b",
                                          inventory.dump_file(game, r).read_text(encoding="utf-8")))
            for r in inventory.REGISTRIES}


def upgrade(old, new, work, old_overrides, new_overrides):
    run = Run(work)
    report = {"seed": SEED, "problems": [], "timings_seconds": run.timings}

    # 1. Build the fixture on the old pins and back it up.
    source = run.game("old", old, old_overrides)
    run.boot("old-generate", source, "initial", [], dump=True)
    items, blocks = samples(source, "item", 3), [b for b in samples(source, "block", 3) if b.split(":")[0] not in UNPLACEABLE]
    run.boot("old-build", source, "restart", checks(fixture(items, blocks)) + [HAS_COLONY])
    # Spawn chunks are released so that the next server's own forceload of them succeeds.
    settle = ["tick sprint 100", "forceload remove 0 0 31 31"]
    run.boot("old-settle", source, "restart", checks(settle))
    before = worldscan.scan(source / "world")
    archive = work / "pre-upgrade.tar.gz"
    began = time.monotonic()
    checksum = backup(source, archive)
    run.timings["backup"] = round(time.monotonic() - began, 1)
    report["fixture"] = {
        "chunks": len(before["chunks"]), "block_entities": len(before["block_entities"]),
        "entities": len(before["entities"]), "block_kinds": len({k[-1] for k in before["blocks"]}),
        "stored_stacks": sum(before["stored"].values()), "save_data": sorted(before["data"]),
        "entity_types": sorted(set(before["entities"].values())),
    }
    for required, present in (("a moving contraption", any("contraption" in n for n in before["entities"].values())),
                              ("a villager", "minecraft:villager" in before["entities"].values()),
                              ("Create track save data", any("track" in n for n in before["data"]))):
        if not present:
            report["problems"].append(f"Fixture is incomplete: no {required}")

    # 2. Upgrade a copy.
    upgraded = run.game("upgraded", new, new_overrides, carry=source)
    run.boot("upgrade-first", upgraded, "initial", [], dump=True)
    # Without forced chunks, a client can join this world with little memory to spare.
    run.boot("upgrade-restart", upgraded, "restart", checks(["tick sprint 100", "forceload remove all"]) + [HAS_COLONY])
    after = worldscan.scan(upgraded / "world")
    report["lost"] = worldscan.compare(before, after)
    old_ids, new_ids = registry_ids(source), registry_ids(upgraded)
    report["removed_ids"] = {r: sorted(old_ids[r] - new_ids[r]) for r in old_ids if old_ids[r] - new_ids[r]}
    # The pack already logs hundreds of data errors. Only those the old server did not log are of interest.
    known = run.errors("old-generate") | run.errors("old-settle")
    report["new_load_errors"] = sorted((run.errors("upgrade-first") | run.errors("upgrade-restart")) - known)
    if report["lost"]:
        report["problems"].append(f"Upgrade lost saved content: {len(report['lost'])} differences")
    if report["removed_ids"]:
        report["problems"].append(f"Candidate removes {sum(map(len, report['removed_ids'].values()))} registry ids")

    # 3. Roll back: restored backup, original pins.
    staging = work / "restored"
    staging.mkdir()
    began = time.monotonic()
    restore(archive, checksum, staging)
    run.timings["restore"] = round(time.monotonic() - began, 1)
    rolled = run.game("rollback", old, old_overrides, carry=staging)
    run.boot("rollback", rolled, "initial", [])
    report["rollback_lost"] = worldscan.compare(before, worldscan.scan(rolled / "world"))
    if report["rollback_lost"]:
        report["problems"].append(f"Rollback lost saved content: {len(report['rollback_lost'])} differences")

    report["disk_mib"] = {name: round(n / 2**20, 1) for name, n in (
        ("world and config", sum(size(source / p) for p in ("world", "config", "defaultconfigs") if (source / p).is_dir())),
        ("backup", archive.stat().st_size), ("mods, old", size(old / "mods")), ("mods, candidate", size(new / "mods")))}
    report["backup_sha256"] = checksum
    return report


def summary(report):
    lines = ["## Upgrade and rollback", "", "**PASSED**" if not report["problems"] else "**FAILED**", ""]
    lines += [f"- {p}" for p in report["problems"]]
    lines += ["", f"Fixture: {json.dumps(report['fixture'])}", "",
              f"Seconds: {json.dumps(report['timings_seconds'])}", "",
              f"Disk (MiB): {json.dumps(report['disk_mib'])}", ""]
    for title, key in (("Lost by the upgrade", "lost"), ("Lost by the rollback", "rollback_lost"),
                       ("New load messages in the upgraded server, for a person to read", "new_load_errors")):
        if report[key]:
            lines += [f"### {title} ({len(report[key])})", *[f"- {x}" for x in report[key][:60]], ""]
    for registry, ids in report["removed_ids"].items():
        lines += [f"### Removed {registry} ids ({len(ids)})", ", ".join(ids[:80]), ""]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--old", type=pathlib.Path, required=True, help="Installed server with the old mods")
    p.add_argument("--new", type=pathlib.Path, required=True, help="Installed server with the candidate mods")
    p.add_argument("--old-overrides", type=pathlib.Path, default=overlay.ROOT / "overrides")
    p.add_argument("--new-overrides", type=pathlib.Path, default=overlay.ROOT / "overrides")
    p.add_argument("--work", type=pathlib.Path, required=True, help="Empty or new folder")
    p.add_argument("--accept-eula", action="store_true")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if work.exists() and any(work.iterdir()):
        p.error("--work must be empty: this test only uses worlds it generated itself")
    report = upgrade(a.old.resolve(), a.new.resolve(), work, a.old_overrides, a.new_overrides)
    (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    text = summary(report)
    (work / "report.md").write_text(text, encoding="utf-8")
    print(text)
    if target := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    raise SystemExit(1 if report["problems"] else 0)


if __name__ == "__main__":
    main()
