"""Check the full pack in a real client on this computer. See README.md beside this file.

  run.py probe --game <minecraft folder> --libraries <launcher libraries>   build the test mod into its mods folder
  run.py check <Name> ...                                                   run checks/<Name>.java in the running game
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import time
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
TOML = """modLoader="javafml"
loaderVersion="[4,)"
license="MIT"
[[mods]]
modId="atcprobe"
"""


def classpath(game, libraries):
    """The libraries this NeoForge version lists in Prism's metadata, the game's own classes and every mod."""
    version = json.loads((HERE.parents[1] / "manifest.json").read_text(encoding="utf-8"))["neoforge"]
    meta = libraries.parent / "meta"
    jars = [libraries / f"net/neoforged/neoforge/{version}/neoforge-{version}-client.jar",
            libraries / f"net/neoforged/neoforge/{version}/neoforge-{version}-universal.jar",
            *libraries.glob("net/minecraft/client/1.21.1-*/*-srg.jar")]
    for name in (f"net.neoforged/{version}.json", "net.minecraft/1.21.1.json"):
        listed = json.loads((meta / name).read_text(encoding="utf-8"))
        for library in listed.get("libraries", []) + listed.get("mavenFiles", []):
            group, artifact, number, *kind = library["name"].split(":")
            jar = libraries / group.replace(".", "/") / artifact / number / (
                "-".join([artifact, number, *kind]) + ".jar")
            if jar.is_file():
                jars.append(jar)
    return ";".join(p.as_posix() for p in [*jars, *game.glob("mods/*.jar")])


def compile_jar(sources, jar, cp, work, extra=()):
    out = work / "classes"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    argfile = work / "javac.args"
    argfile.write_text(f'-nowarn -proc:none -processorpath "{out.as_posix()}" -d "{out.as_posix()}" -cp "{cp}"\n'
                       + "".join(f'"{s.as_posix()}"\n' for s in sources), encoding="utf-8")
    subprocess.run(["javac", "-J-Xmx2G", f"@{argfile}"], check=True)
    partial = jar.with_suffix(".part")
    with zipfile.ZipFile(partial, "w") as z:
        for path in out.rglob("*.class"):
            z.write(path, path.relative_to(out).as_posix())
        for name, text in extra:
            z.writestr(name, text)
    partial.replace(jar)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["probe", "check"])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--work", type=pathlib.Path, default=pathlib.Path(os.environ.get("ATC_WORK", "atc-work")))
    parser.add_argument("--game", type=pathlib.Path)
    parser.add_argument("--libraries", type=pathlib.Path)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    work = args.work.resolve()
    saved = work / "classpath.txt"
    for folder in ("cmd", "out", "build"):
        (work / folder).mkdir(parents=True, exist_ok=True)
    if args.action == "probe":
        saved.write_text(classpath(args.game, args.libraries), encoding="utf-8")
        compile_jar([HERE / "probe/Probe.java"], args.game / "mods/zz-atcprobe.jar",
                    saved.read_text(encoding="utf-8"), work / "build",
                    [("META-INF/neoforge.mods.toml", TOML)])
        return
    cp = saved.read_text(encoding="utf-8") + ";" + (work / "build/probe.jar").as_posix()
    for number, name in enumerate(args.names):
        stamp = f"{int(time.time())}-{number}-{name}"
        shutil.copyfile(next((work / "client/minecraft/mods").glob("zz-atcprobe.jar")), work / "build/probe.jar")
        build = work / "build" / name
        build.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / f"checks/{name}.java", build / "Step.java")  # javac wants the class's own name
        compile_jar([build / "Step.java", *sorted((HERE / "checks/lib").glob("*.java"))],
                    work / f"cmd/{stamp}.jar", cp, build)
        log, deadline = work / f"out/{stamp}.log", time.time() + args.timeout
        while not (log.exists() and log.read_text(encoding="utf-8", errors="replace").rstrip().endswith("DONE")):
            if time.time() > deadline:
                raise SystemExit(f"{name}: no answer from the game. See {log}")
            time.sleep(1)
        print(f"== {name}  ({log})")
        print(log.read_text(encoding="utf-8", errors="replace"))


if __name__ == "__main__":
    main()
