"""Read-only first-join recipe state and saved advancement fingerprints."""
import hashlib
import json
import re
import uuid

def login_name(log):
    names = set(re.findall(r"\b([A-Za-z0-9_]{1,16})\[[^\]\n]+\] logged in with entity id", log))
    if len(names) != 1:
        raise RuntimeError(f"Expected one disposable login name, found {sorted(names)}")
    return names.pop()


def player_id(name):
    # Minecraft's offline UUID is Java UUID.nameUUIDFromBytes("OfflinePlayer:" + name).
    return uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + name).encode(), usedforsecurity=False).digest(), version=3)


def fingerprint(values):
    values = sorted(set(values))
    return len(values), hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


RECIPE_STATE = r"ATC_FIRST_JOIN_RECIPES available=(\d+):([0-9a-f]{64}) known=(\d+):([0-9a-f]{64})"


def recipe_state(match):
    available, available_hash, known, known_hash = match.groups()
    if int(available) <= 0 or int(known) > int(available):
        raise RuntimeError("Invalid live recipe state")
    return {"available recipes": (int(available), available_hash),
            "known recipes": (int(known), known_hash)}


def show_all(folder):
    """Recipe Essentials can show every recipe without persisting vanilla unlocks."""
    config = folder / "config" / "recipeessentials.json"
    if not config.is_file():
        return False
    value = json.loads(config.read_text()).get("recipebookShowAll", False)
    if isinstance(value, dict):
        value = value.get("recipebookShowAll", False)
    return value is True


def snapshot(world, name):
    player = str(player_id(name))
    advancements = json.loads((world / "advancements" / f"{player}.json").read_text())
    criteria = [(key, criterion) for key, value in advancements.items()
                if isinstance(value, dict) for criterion in value.get("criteria", {})]
    return {"criteria": fingerprint(criteria),
            "recipe criteria": fingerprint((key, criterion) for key, criterion in criteria if "/recipes/" in key or ":recipes/" in key)}
