"""Generate a new normal world with the full pack: patches of the Overworld, the Nether and the End."""
import argparse
import pathlib

import smoke

# The Overworld takes about 10 seconds a patch and the others 2 to 4, in a job that may take four minutes in all.
# Far apart, so they meet different biomes and structures. The seed is fixed, so a failure can be repeated.
# Block positions, which must be multiples of 16.
PLACES = {
    "overworld": [(3008, 0), (0, -4992)],
    "the_nether": [(0, 0), (1504, -800)],
    "the_end": [(0, 0), (1504, 0)],
}
SIDE = 8  # Chunks


def checks():
    """Ask for every patch, then wait until all its chunks run. A chunk that never finishes fails its patch."""
    steps = []
    patches = [(dimension, x, z) for dimension, places in PLACES.items() for x, z in places]
    for dimension, x, z in patches:
        end = SIDE * 16 - 1
        steps.append({"name": f"ask for {dimension} {x} {z}", "phase": "initial",
                      "command": f"execute in minecraft:{dimension} run forceload add {x} {z} {x + end} {z + end}",
                      "expect": r"(Marked|marked).*chunk", "seconds": 180})
    for dimension, x, z in patches:
        loaded = " ".join(f"if loaded {x + i * 16} 64 {z + j * 16}" for i in range(SIDE) for j in range(SIDE))
        done = f"ATC_TERRAIN_{dimension}_{x}_{z}"
        steps.append({"name": f"generate {SIDE * SIDE} chunks in {dimension} at {x} {z}", "phase": "initial",
                      "command": f"execute in minecraft:{dimension} {loaded} run say {done}",
                      "expect": rf"\[Server\] {done}$", "repeat": True, "seconds": 120})
    # Entities and blocks of the new terrain get to run too.
    steps.append({"name": "run the new terrain", "phase": "initial", "command": "tick sprint 100",
                  "expect": "Sprint completed", "seconds": 120})
    return steps


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=pathlib.Path, required=True)
    p.add_argument("--seed", type=int, default=431902)
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ (combined pack only)")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    smoke.ensure_server(work)
    smoke.configure(work, a.seed, overrides=a.overrides)
    smoke.run_server(work, "initial", checks())
    print(f"Generated {sum(map(len, PLACES.values())) * SIDE * SIDE} chunks of normal terrain in {len(PLACES)} dimensions")


if __name__ == "__main__":
    main()
