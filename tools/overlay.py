"""Copy our integration files from overrides/ into a disposable game directory."""
import argparse
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]


def apply(game):
    """Our datapacks are not here: atccompat carries them, so that single-player worlds get them too."""
    for name in ("config", "defaultconfigs"):
        folder = ROOT / "overrides" / name
        if folder.is_dir():
            shutil.copytree(folder, game / name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns(".gitkeep"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=pathlib.Path)
    apply(p.parse_args().game)
