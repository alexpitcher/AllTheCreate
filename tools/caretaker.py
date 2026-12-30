"""Check that Colony Caretaker's generated config keeps its inactive defaults."""
import argparse
import pathlib
import tomllib


def check(game):
    configs = [p for folder in ("config", "world/serverconfig")
               for p in (game / folder).glob("colonycaretaker-server.toml")]
    if not configs:
        raise SystemExit(f"No generated Caretaker config. Found {list(game.rglob('*caretaker*.toml'))}")
    for config in configs:
        print("Checking", config)
        d = tomllib.loads(config.read_text(encoding="utf-8"))
        expected = {("keepAlive", "keepActiveColonies"): [], ("commands", "playerAccess"): "NONE",
                    ("commands", "extraPlayers"): [], ("commands", "stockHookFile"): ""}
        for (table, key), value in expected.items():
            if d[table][key] != value:
                raise SystemExit(f"{config}: {table}.{key} is {d[table][key]!r}, expected {value!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=pathlib.Path)
    check(p.parse_args().game)
