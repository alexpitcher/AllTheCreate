"""One-shot main flight worker for a dedicated, isolated lab; call from a private timer/CI.

Never register a production VM as a runner for this public repository. The operator
must trust every main commit as reviewed code, because lab preparation runs it.
Only the newest observed main SHA is queued; each is attempted at most once.
"""
import argparse
import fcntl
import json
import os
import pathlib
import subprocess
import sys
import tempfile

import lab

REPO = "https://github.com/alexpitcher/AllTheCreate.git"
REF = "refs/atc/flight-main"


def poll(args):
    root = args.lab_dir.resolve()
    if root == lab.ROOT or root in lab.ROOT.parents or lab.ROOT in root.parents:
        raise ValueError("Use a private lab directory outside the controller repository")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError("Lab directory must be operator-owned and mode 0700")
    state = root / "main-flight"
    state.mkdir(mode=0o700, exist_ok=True)
    env = lab.clean_env()
    git = ["git", "-c", "core.hooksPath=/dev/null", "-C", str(lab.ROOT)]
    with (state / "worker.lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Another main flight worker is running")
            return 0
        # Fetch only the fixed public repository's main branch, never a PR or arbitrary ref.
        subprocess.run([*git, "fetch", "--no-tags", REPO, f"+refs/heads/main:{REF}"],
                       env=env, check=True, timeout=120)
        sha = lab.exact_sha(subprocess.check_output([*git, "rev-parse", REF + "^{commit}"],
                                                  env=env, text=True, timeout=30).strip())
        marker = state / (sha + ".json")
        if marker.exists() and not args.retry:
            print(f"{sha} already attempted: {marker}")
            return 0
        if not os.environ.get("CURSEFORGE_API_KEY"):
            raise ValueError("Set authorized CURSEFORGE_API_KEY through a private mechanism")
        # The checkout is a sibling, not inside the private lab evidence directory.
        with tempfile.TemporaryDirectory(prefix="atc-main-", dir=root.parent) as tmp:
            checkout = pathlib.Path(tmp) / "checkout"
            subprocess.run([*git, "worktree", "add", "--detach", str(checkout), sha],
                           env=env, check=True, timeout=120)
            try:
                cmd = [sys.executable, str(checkout / "tools/lab.py"), "--ref", sha,
                       "--lab-dir", str(root), "--accepted-reviewed-code", "--accept-eula", "--singleplayer",
                       "--stay", str(args.explore), "--client-memory-gb", str(args.heap),
                       "--container-memory-gb", str(args.container_memory), "--cpus", str(args.cpus),
                       "--seed", str(args.seed), "--view-distance", str(args.distance),
                       "--simulation-distance", str(args.distance)]
                if args.gpu_xauthority:
                    cmd += ["--gpu-xauthority", str(args.gpu_xauthority.resolve())]
                code = subprocess.run(cmd, env=dict(env, CURSEFORGE_API_KEY=os.environ["CURSEFORGE_API_KEY"])).returncode
                temporary = marker.with_suffix(".tmp")
                temporary.write_text(json.dumps({"commit": sha, "exit_code": code,
                    "renderer": "nvidia-required" if args.gpu_xauthority else "software",
                    "heap_gib": args.heap, "container_gib": args.container_memory, "cpus": args.cpus,
                    "seed": args.seed, "distance": args.distance, "explore_seconds": args.explore}, indent=2) + "\n")
                temporary.replace(marker)
                return code
            finally:
                subprocess.run([*git, "worktree", "remove", "--force", str(checkout)], env=env, check=True, timeout=120)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab-dir", required=True, type=pathlib.Path)
    p.add_argument("--trust-reviewed-main", action="store_true", help="Operator confirms every main push is trusted/reviewed")
    p.add_argument("--accept-eula", action="store_true")
    renderer = p.add_mutually_exclusive_group(required=True)
    renderer.add_argument("--gpu-xauthority", type=pathlib.Path)
    renderer.add_argument("--software", action="store_true", help="Explicit CPU-only diagnostic; not GPU evidence")
    p.add_argument("--explore", type=int, default=1800, choices=range(30, 1801), metavar="SECONDS")
    p.add_argument("--heap", type=int, default=16, choices=range(4, 21), metavar="GIB")
    p.add_argument("--container-memory", type=int, default=24, choices=range(24, 49), metavar="GIB")
    p.add_argument("--cpus", type=int, default=min(len(os.sched_getaffinity(0)), 12))
    p.add_argument("--seed", type=int, default=-7564885385557013715)
    p.add_argument("--distance", type=int, default=12, choices=range(4, 13))
    p.add_argument("--retry", action="store_true", help="Explicitly rerun the current SHA")
    args = p.parse_args()
    if not args.trust_reviewed_main or not args.accept_eula:
        p.error("Confirm reviewed-main trust policy and EULA first")
    return poll(args)


if __name__ == "__main__":
    sys.exit(main())
