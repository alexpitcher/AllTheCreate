"""Exercise a disposable, isolated dedicated server. Never run on a live world."""
import argparse
import hashlib
import json
import os
import pathlib
import queue
import re
import subprocess
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run_server(work, phase):
    log = work / f"smoke-{phase}.log"
    with log.open("w", encoding="utf-8") as f:
        proc = subprocess.Popen(["bash", "run.sh", "nogui"], cwd=work, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        lines = queue.Queue()
        def reader():
            for line in proc.stdout:
                f.write(line)
                f.flush()
                print(line, end="", flush=True)
                lines.put(line)
            lines.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        def wait_for(pattern, seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                try:
                    line = lines.get(timeout=min(1, max(0.01, end-time.monotonic())))
                except queue.Empty:
                    continue
                if line is None:
                    raise RuntimeError(f"Server exited before {pattern!r}: {proc.poll()}")
                if re.search(pattern, line):
                    return
            raise TimeoutError(f"Timed out waiting for {pattern!r}")
        def send(cmd):
            proc.stdin.write(cmd + "\n")
            proc.stdin.flush()
        try:
            wait_for(r'Done \([\d.]+s\)! For help', 600)
            if phase == "initial":
                send("forceload add 0 0 31 31")
                wait_for(r"(Marked|marked).*chunk", 120)
                send("setblock 8 250 8 create:andesite_casing")
                wait_for(r"Changed the block at", 60)
                send("save-all flush")
                wait_for(r"Saved the game", 120)
            else:
                send("execute if block 8 250 8 create:andesite_casing run say ATC_PERSISTED")
                wait_for(r"\[Server\] ATC_PERSISTED", 60)
            send("stop")
            if proc.wait(timeout=180) != 0:
                raise RuntimeError(f"Server exit code {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            thread.join(timeout=10)
    if not (work / "world" / "level.dat").is_file():
        raise RuntimeError("No saved world")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=pathlib.Path, required=True)
    p.add_argument("--seed", type=int, default=431902)
    p.add_argument("--accept-eula", action="store_true")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    m = json.loads((ROOT / "manifest.json").read_text())
    version = m["neoforge"]
    work.mkdir(parents=True, exist_ok=True)
    installer = work / "installer.jar"
    url = f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{version}/neoforge-{version}-installer.jar"
    urllib.request.urlretrieve(url, installer)
    with installer.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != m["installer_sha256"]:
            raise ValueError("NeoForge installer digest mismatch")
    subprocess.run(["java", "-jar", "installer.jar", "--installServer"], cwd=work, check=True, timeout=900)
    (work / "eula.txt").write_text("eula=true\n")
    (work / "server.properties").write_text(f"server-ip=127.0.0.1\nserver-port=25565\nlevel-seed={a.seed}\nview-distance=4\nsimulation-distance=4\nmax-players=2\nspawn-protection=0\n")
    (work / "user_jvm_args.txt").write_text("-Xms1G\n-Xmx5G\n")
    run_server(work, "initial")
    run_server(work, "restart")
    print("Server boot, forced chunk generation, save and restart passed")


if __name__ == "__main__":
    main()
