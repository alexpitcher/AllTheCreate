"""Human-operated, single-lease Minecraft test lab. Run only reviewed, trusted commits.

The controller never accepts remote commands and the game container has no network.
Only preparation touches upstream downloads. Results stay private on this machine.
"""
import argparse
import fcntl
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import uuid
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]


def clean_env():
    # Do not inherit GitHub tokens, proxy credentials, SSH agent, Docker endpoint,
    # Java injection variables, CurseForge key or arbitrary host environment.
    return {key: os.environ[key] for key in
            ("PATH", "HOME", "JAVA_HOME_21_X64", "JAVA_HOME_25_X64", "LANG")
            if key in os.environ}


def exact_sha(value):
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise argparse.ArgumentTypeError("Use an exact 40-character reviewed commit SHA")
    return value


def archive_checkout(source, sha, destination, env):
    actual = subprocess.check_output(["git", "-C", str(source), "rev-parse", sha + "^{commit}"],
                                     env=env, text=True).strip()
    if actual != sha:
        raise ValueError("Commit differs from the requested SHA")
    archive = destination.parent / "source.tar"
    subprocess.run(["git", "-C", str(source), "archive", "--format=tar", "-o", str(archive), sha],
                   env=env, check=True, timeout=60)
    destination.mkdir()
    with tarfile.open(archive) as tar:
        if any(not (m.isfile() or m.isdir()) for m in tar.getmembers()):
            raise ValueError("Lab source must not contain links or special files")
        tar.extractall(destination, filter="data")
    archive.unlink()


def contained(path, folder):
    """A container could write here, so no part of the path may be a link that leads out of the folder."""
    if path.is_symlink() or not path.is_file() or path.resolve() != folder.resolve() / path.relative_to(folder):
        raise RuntimeError(f"{path.name} is missing or is a link")


def cache_key(source):
    digest = hashlib.sha256()
    for name in ("tools/client.Dockerfile", "tools/client_box.sh", "tools/smoke.py", "manifest.json"):
        digest.update(name.encode())
        digest.update((source / name).read_bytes())
    return digest.hexdigest()[:24]


def write_report(path, sha, stages):
    required = {"source", "prepare", "compat", "public", "curseforge", "client-mods", "join", "loader", "cleanup"}
    failure = any(s["status"] != "passed" for s in stages) or not required <= {s["name"] for s in stages}
    if failure and all(s["status"] == "passed" for s in stages):
        stages = [*stages, {"name": "completeness", "seconds": 0, "status": "failed"}]
    report = {"commit": sha, "success": bool(stages) and not failure and stages[-1]["name"] == "cleanup",
              "stages": stages}
    (path / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    suite = ET.Element("testsuite", name="ATC lab", tests=str(len(stages)),
                       failures=str(sum(s["status"] != "passed" for s in stages)))
    for stage in stages:
        case = ET.SubElement(suite, "testcase", name=stage["name"], time=str(stage["seconds"]))
        if stage["status"] != "passed":
            ET.SubElement(case, "failure", message=stage["status"])
    ET.ElementTree(suite).write(path / "junit.xml", encoding="utf-8", xml_declaration=True)
    return report["success"]


def phase(stages, name, action):
    start = time.monotonic()
    status = "failed"
    try:
        action()
        status = "passed"
    finally:
        stages.append({"name": name, "seconds": round(time.monotonic() - start, 3), "status": status})


def validate_resources(args):
    single = getattr(args, "singleplayer", False)
    if not 3 <= args.server_memory_gb <= 20 or not 4 <= args.client_memory_gb <= (20 if single else 12):
        raise ValueError("Server heap must be 3–20 GiB; client heap 4–12 GiB (20 for single-player)")
    if not 24 <= args.container_memory_gb <= 48:
        raise ValueError("Container memory must be 24–48 GiB")
    if (0 if single else args.server_memory_gb) + args.client_memory_gb + 4 > args.container_memory_gb:
        raise ValueError("Reserve at least 4 GiB inside the container for non-heap memory")
    if not 1 <= args.cpus <= min(len(os.sched_getaffinity(0)), 12):
        raise ValueError("CPU limit must be between 1 and the smaller of 12 and available CPUs")
    # Local Docker daemon only; leave additional memory for the isolated VM itself.
    available = next((int(line.split()[1]) for line in pathlib.Path("/proc/meminfo").read_text().splitlines()
                      if line.startswith("MemAvailable:")), 0)
    if available < (args.container_memory_gb + 2) * 1024 * 1024:
        raise ValueError("Insufficient available host memory for container plus 2 GiB reserve")


def execute(args):
    validate_resources(args)
    if args.gpu_xauthority:
        authority = args.gpu_xauthority.resolve(strict=True)
        if (not authority.is_file() or authority.stat().st_uid != os.getuid() or authority.stat().st_mode & 0o077
                or ":" in str(authority) or not pathlib.Path("/tmp/.X11-unix/X99").is_socket()):
            raise ValueError("GPU requires a private operator-owned Xauthority and dedicated X99 socket")
    root = args.lab_dir.resolve()
    if root == ROOT or root in ROOT.parents or ROOT in root.parents:
        raise ValueError("Choose a private lab directory outside the repository")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError("Lab directory must be owned by the operator and mode 0700")
    env = clean_env()
    for key in ("JAVA_HOME_21_X64", "JAVA_HOME_25_X64"):
        if not pathlib.Path(env.get(key, "/nonexistent"), "bin/java").is_file():
            raise ValueError(f"Set {key} to an installed JDK")
    key = os.environ.get("CURSEFORGE_API_KEY")
    if not key:
        raise ValueError("An authorized CurseForge key is required")
    run_id = uuid.uuid4().hex
    with (root / "lab.lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another lab run owns the lease") from None
        run = root / "runs" / run_id
        run.mkdir(mode=0o700, parents=True)
        source = run / "source"
        game = run / "game"
        evidence = run / "evidence"
        evidence.mkdir()
        stages = []
        env.update(ATC_LAB_RUN_ID=run_id, ATC_LAB_ISOLATED="1", RESULTS=str(evidence),
                   ATC_LAB_MEMORY_GB=str(args.container_memory_gb), ATC_LAB_CPUS=str(args.cpus))
        if args.gpu_xauthority:
            env.update(ATC_LAB_GPU="1", ATC_GPU_XAUTHORITY=str(authority))
        (run / "settings.json").write_text(json.dumps({
            "commit": args.ref, "mode": "singleplayer" if args.singleplayer else "dedicated",
            "gpu_required": bool(args.gpu_xauthority), "server_heap_gib": None if args.singleplayer else args.server_memory_gb, "client_heap_gib": args.client_memory_gb,
            "container_memory_gib": args.container_memory_gb, "cpus": args.cpus, "seed": args.seed, "collector": args.collector,
            "quick": args.quick, "view_distance": args.view_distance,
            "simulation_distance": args.simulation_distance, "stay_seconds": args.stay, "terrain_route": args.terrain_route
        }, indent=2) + "\n")

        def command(name, cmd, extra=None, timeout=900):
            # Only operator-visible logs; do not upload downloaded binaries or worlds.
            print(f"[{run_id}] {name}", flush=True)
            def action():
                with (run / (name + ".log")).open("wb") as log:
                    proc = subprocess.Popen(cmd, env=dict(env, **(extra or {})), cwd=run,
                                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                    try:
                        if proc.wait(timeout=timeout):
                            raise RuntimeError(f"{name} failed; see {log.name}")
                    except BaseException:
                        if proc.poll() is None:
                            os.killpg(proc.pid, signal.SIGKILL)
                            proc.wait()
                        raise
            phase(stages, name, action)

        def cleanup():
            # Only exact run-owned containers, never anything else on the host.
            ids = subprocess.check_output(["docker", "ps", "-aq", "--filter", "label=atc.lab.run=" + run_id],
                                          env=env, text=True, timeout=30).split()
            if ids:
                subprocess.run(["docker", "rm", "-f", *ids], env=env, check=True, timeout=30)
            (run / "source.tar").unlink(missing_ok=True)
            for folder in (game, source):
                if folder.exists():
                    shutil.rmtree(folder)

        try:
            phase(stages, "source", lambda: archive_checkout(ROOT, args.ref, source, env))
            # Only reviewed local commits. Preparation executes trusted source with upstream access;
            # never expose this CLI as a public PR runner.
            cache = root / "cache" / cache_key(source)
            cache.mkdir(parents=True, exist_ok=True)
            env["IMAGE_CACHE"] = str(cache)
            box = str(source / "tools/client_box.sh")
            command("prepare", ["bash", box, "prepare", str(game), str(source)])
            command("compat", ["docker", "run", "--rm", "--init", "--label", "atc.lab.run=" + run_id,
                     "--user", f"{os.getuid()}:{os.getgid()}", "--cap-drop", "ALL", "--security-opt",
                     "no-new-privileges", "-e", "GRADLE_USER_HOME=/tmp/gradle", "-v",
                     f"{source}:/work", "-w", "/work", "gradle:8.10.2-jdk21", "gradle", "-p", "compat", "build"])
            server_mods, client_mods = (game / side / "mods" for side in ("server", "client"))
            server_mods.mkdir(exist_ok=True)
            tool = str(source / "tools/combined.py")
            command("public", [sys.executable, tool, "public", "--output", str(server_mods)])
            command("curseforge", [sys.executable, tool, "curseforge", "--output", str(server_mods)],
                    {"CURSEFORGE_API_KEY": key})
            jar, = (source / "compat/build/libs").glob("atccompat-*.jar")
            contained(jar, source)
            shutil.copy2(jar, server_mods)
            shutil.copytree(server_mods, client_mods, dirs_exist_ok=True)
            command("client-mods", [sys.executable, tool, "client", "--output", str(client_mods)])
            options = ["--overrides", "--collector", args.collector, "--client-memory", f"{args.client_memory_gb}G",
                       "--server-memory", f"{args.server_memory_gb}G", "--stay", str(args.stay),
                       "--seed", str(args.seed), "--view-distance", str(args.view_distance),
                       "--simulation-distance", str(args.simulation_distance), "--perf-output", "/results/performance.json",
                       "--timeout", "900", "--lab-evidence", "/results/screenshots",
                       "--village", "settlements:base_villager", "--expect", "Registered generated vanilla village"]
            if args.quick:
                options.append("--quick")
            if args.terrain_route:
                options.append("--terrain-route")
            if args.singleplayer:
                options = ["--overrides", "--memory", f"{args.client_memory_gb}G", "--seed", str(args.seed),
                           "--distance", str(args.view_distance), "--explore", str(args.stay),
                           "--output", "/results/single.json", "--profile-dir", "/results/profiles"]
                if args.gpu_xauthority:
                    options.append("--gpu")
                # This is evidence, not a new release gate. Do not claim 8 GiB thresholds apply to other heaps.
                command("join", ["bash", box, "single", str(game), str(source), *options], timeout=args.stay + 1800)
            else:
                command("join", ["bash", box, "run", str(game), str(source), *options], timeout=args.stay + 1500)
            def verify_loader():
                from logcheck import check_loader
                expected = json.loads((source / "manifest.json").read_text())["neoforge"]
                for side in (("client",) if args.singleplayer else ("server", "client")):
                    logfile = evidence / "logs" / side / "latest.log"
                    contained(logfile, evidence)
                    check_loader(logfile.read_text(errors="replace"), expected)
            phase(stages, "loader", verify_loader)
        except BaseException as exc:
            # Even failure before a timed command (e.g. no compat JAR) must fail the report.
            stages.append({"name": "run", "seconds": 0, "status": "failed"})
            print(f"Lab run failed: {exc}", file=sys.stderr)
        finally:
            try:
                phase(stages, "cleanup", cleanup)
            except Exception as exc:
                print(f"Cleanup failed: {exc}; inspect exact run label {run_id}", file=sys.stderr)
            success = write_report(run, args.ref, stages)
            print(f"Results: {run}", flush=True)
        return 0 if success else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ref", required=True, type=exact_sha)
    p.add_argument("--lab-dir", required=True, type=pathlib.Path)
    p.add_argument("--accepted-reviewed-code", action="store_true", help="Confirm commit is reviewed/trusted, not an arbitrary PR")
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--singleplayer", action="store_true", help="Fly on real terrain in a new integrated-server world")
    p.add_argument("--gpu-xauthority", type=pathlib.Path, help="Private cookie file for the isolated worker's NVIDIA X99 display")
    p.add_argument("--quick", action="store_true", help="Use flat terrain")
    p.add_argument("--stay", type=int, default=75)
    p.add_argument("--collector", choices=("g1", "parallel"), default="g1")
    p.add_argument("--terrain-route", action="store_true", help="Exercise three normal-terrain waypoints")
    p.add_argument("--server-memory-gb", type=int, default=3)
    p.add_argument("--client-memory-gb", type=int, default=6)
    p.add_argument("--container-memory-gb", type=int, default=24)
    p.add_argument("--cpus", type=int, default=min(len(os.sched_getaffinity(0)), 12))
    p.add_argument("--seed", type=int, default=431902)
    p.add_argument("--view-distance", type=int, choices=range(4, 13), default=4)
    p.add_argument("--simulation-distance", type=int, choices=range(4, 13), default=4)
    args = p.parse_args()
    if not args.accept_eula or not args.accepted_reviewed_code or not 30 <= args.stay <= 1800:
        p.error("Confirm reviewed code and EULA; stay must be 30–1800 seconds")
    if args.gpu_xauthority and not args.singleplayer:
        p.error("--gpu-xauthority requires --singleplayer")
    if args.singleplayer and (args.quick or args.terrain_route or args.view_distance != args.simulation_distance or args.collector != "g1"):
        p.error("Single-player uses normal terrain, equal view/simulation distances and G1")
    if args.terrain_route and (args.quick or args.stay < 300):
        p.error("--terrain-route requires normal terrain and --stay >= 300")
    if args.ref != subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                          env=clean_env(), text=True).strip():
        p.error("Check out the exact reviewed commit before running its controller")
    dirty = subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                                   env=clean_env(), text=True)
    if dirty.strip():
        p.error("Tracked checkout has modifications; use a clean reviewed commit")
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    return execute(args)


if __name__ == "__main__":
    sys.exit(main())
