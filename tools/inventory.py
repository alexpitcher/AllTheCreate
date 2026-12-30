"""Turn a test server's registry dumps and mod JARs into CSVs for planning changes.

registry.csv is authoritative: it is what the running server registered. tags.csv and
recipes.csv are read from the JARs, so they include entries that load conditions or errors may
drop in game. Names come from English language files. data-errors.csv lists load errors.
"""
import argparse
import csv
import io
import json
import pathlib
import re
import shutil
import tomllib
import zipfile

import logcheck

# Server registry -> the prefix its language keys use.
NAMED = {"item": "item", "block": "block", "entity_type": "entity", "mob_effect": "effect",
         "enchantment": "enchantment", "fluid": "fluid_type", "worldgen/biome": "biome"}
REGISTRIES = [f"minecraft:{r}" for r in (
    "entity_type", "item", "block", "fluid", "block_entity_type", "recipe_type", "recipe_serializer",
    "mob_effect", "enchantment", "villager_profession", "point_of_interest_type", "menu",
    "worldgen/biome", "worldgen/structure", "dimension_type")]
RECIPE = re.compile(r"data/([^/]+)/recipes?/(.+)\.json$")
TAG = re.compile(r"data/([^/]+)/tags/(.+)\.json$")


def dump_file(game, registry):
    """Where /neoforge dump registry writes one registry."""
    namespace, path = registry.split(":")
    return game / "dumps/registry" / namespace / (re.sub(r"[/:.]", "_", path) + ".txt")


def archives(data, name):
    """A JAR and the JARs nested inside it."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        yield name, z
        for entry in z.namelist():
            if entry.startswith("META-INF/jarjar/") and entry.endswith(".jar"):
                yield from archives(z.read(entry), name)


def load_json(z, entry):
    try:
        return json.loads(z.read(entry).decode("utf-8-sig"))
    except ValueError:
        return None


def references(node, keys):
    """Every item, fluid or tag id found under the given JSON keys."""
    found = set()
    def walk(value, wanted):
        if isinstance(value, dict):
            for key, child in value.items():
                if wanted and key in ("item", "id", "fluid") and isinstance(child, str):
                    found.add(child)
                elif wanted and key in ("tag", "fluid_tag") and isinstance(child, str):
                    found.add("#" + child)
                else:
                    walk(child, wanted or key in keys)
        elif isinstance(value, list):
            for child in value:
                walk(child, wanted)
        elif wanted and isinstance(value, str) and ":" in value:
            found.add(value)
    walk(node, False)
    return " ".join(sorted(found))


def scan(mods):
    names, mod_rows, recipes, tags = {}, [], [], []
    for jar in sorted(mods.glob("*.jar")):
        for file, z in archives(jar.read_bytes(), jar.name):
            entries = z.namelist()
            if "META-INF/neoforge.mods.toml" in entries:
                try:
                    meta = tomllib.loads(z.read("META-INF/neoforge.mods.toml").decode("utf-8-sig"))
                except (tomllib.TOMLDecodeError, UnicodeDecodeError):
                    meta = {}
                for mod in meta.get("mods", []):
                    mod_rows.append({"mod_id": mod.get("modId", ""), "name": mod.get("displayName", ""),
                                     "version": mod.get("version", ""), "jar": file})
            for entry in entries:
                if entry.startswith("assets/") and entry.endswith("/lang/en_us.json"):
                    data = load_json(z, entry)
                    if isinstance(data, dict):
                        names.update(data)
                elif match := TAG.match(entry):
                    data = load_json(z, entry)
                    if isinstance(data, dict):
                        for value in data.get("values", []):
                            member = value.get("id", "") if isinstance(value, dict) else value
                            tags.append({"tag": f"{match[1]}:{match[2]}", "value": member, "jar": file})
                elif match := RECIPE.match(entry):
                    data = load_json(z, entry)
                    if isinstance(data, dict):
                        recipes.append({
                            "id": f"{match[1]}:{match[2]}", "type": data.get("type", ""),
                            "inputs": references(data, {"ingredient", "ingredients", "key", "base",
                                                        "addition", "template"}),
                            "outputs": references(data, {"result", "results", "output"}),
                            "conditional": "yes" if "neoforge:conditions" in data else "no", "jar": file})
    return names, mod_rows, recipes, tags


def write(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)


def build(game, output):
    names, mods, recipes, tags = scan(game / "mods")
    rows = []
    for registry in REGISTRIES:
        short = registry.split(":")[1]
        for line in dump_file(game, registry).read_text(encoding="utf-8").split():
            namespace, path = line.split(":", 1)
            prefix = NAMED.get(short)
            name = names.get(f"{prefix}.{namespace}.{path.replace('/', '.')}", "") if prefix else ""
            rows.append({"registry": short, "id": line, "namespace": namespace, "name": name})
    output.mkdir(parents=True, exist_ok=True)
    write(output / "registry.csv", ["registry", "id", "namespace", "name"], rows)
    write(output / "mods.csv", ["mod_id", "name", "version", "jar"], mods)
    write(output / "recipes.csv", ["id", "type", "inputs", "outputs", "conditional", "jar"], recipes)
    write(output / "tags.csv", ["tag", "value", "jar"], tags)
    log = game / "smoke-initial.log"
    if log.is_file():
        found = logcheck.signatures(log.read_text(encoding="utf-8", errors="replace"))
        write(output / "data-errors.csv", ["kind", "id"],
              [dict(zip(("kind", "id"), line.split(" ", 1))) for line in sorted(found)])
    # Generated defaults, the starting point for anything added to overrides/.
    for source in ("config", "world/serverconfig"):
        if (game / source).is_dir():
            shutil.copytree(game / source, output / source, dirs_exist_ok=True)
    print(f"Inventory: {len(rows)} registry entries, {len(mods)} mods, {len(recipes)} recipe files")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=pathlib.Path, help="Server directory after smoke.py --dump")
    p.add_argument("--output", type=pathlib.Path, required=True)
    a = p.parse_args()
    build(a.game, a.output)
