"""Copy our integration files from overrides/ into a disposable game directory."""
import argparse
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]


def apply(game, datapacks=False):
    """Datapacks go straight into the world folder, so only a dedicated server takes them."""
    targets = {"config": "config", "defaultconfigs": "defaultconfigs"}
    if datapacks:
        targets["datapacks"] = "world/datapacks"
    for source, target in targets.items():
        folder = ROOT / "overrides" / source
        if folder.is_dir():
            shutil.copytree(folder, game / target, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns(".gitkeep"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=pathlib.Path)
    apply(p.parse_args().game)
