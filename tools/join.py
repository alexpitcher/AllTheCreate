"""Join a disposable dedicated server with a real game client and stay connected.

HeadlessMC starts the client with an offline account, so the server runs in offline mode and listens on
localhost only. Never point this at a live world.
"""
import argparse
import os
import pathlib
import re
import signal
import subprocess
import time

import smoke

ADDRESS = "127.0.0.1:25565"
# The first-start screens would otherwise wait for a click and block the join.
OPTIONS = "onboardAccessibility:false\nskipMultiplayerWarning:true\npauseOnLostFocus:false\ntutorialStep:none\nrenderDistance:4\nmaxFps:30\n"
LEFT = re.compile(r"lost connection|left the game|Encountered an unexpected exception|This crash report has been saved")


class Game:
    """A process writing to a log file, in its own group so that its children stop with it."""
    def __init__(self, name, command, cwd, log, env=None):
        self.name, self.path, self.read = name, log, 0
        self.out = log.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=self.out,
                                     stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def send(self, line):
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def new_text(self):
        with self.path.open(encoding="utf-8", errors="replace") as f:
            f.seek(self.read)
            text = f.read()
            self.read = f.tell()
        return text

    def stop(self):
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait()
        self.out.close()


def wait_for(pattern, seconds, server, client=None):
    """Wait for a server log line; stop early if either side goes away."""
    began, end, seen = time.monotonic(), time.monotonic() + seconds, ""
    while time.monotonic() < end:
        seen += server.new_text()
        if re.search(pattern, seen):
            return time.monotonic() - began
        for game in filter(None, (server, client)):
            if game.proc.poll() is not None:
                raise RuntimeError(f"The {game.name} exited with code {game.proc.returncode} before {pattern!r}")
        time.sleep(0.5)
    raise TimeoutError(f"The server log never showed {pattern!r}")


def stay(seconds, server, client):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        lost = LEFT.search(server.new_text())
        if lost:
            raise RuntimeError(f"The player did not stay connected: {lost[0]}")
        for game in (server, client):
            if game.proc.poll() is not None:
                raise RuntimeError(f"The {game.name} exited with code {game.proc.returncode} while connected")
        time.sleep(1)


def report(line):
    print(line, flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"- {line}\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--server", type=pathlib.Path, required=True, help="Folder with the server's mods/")
    p.add_argument("--client", type=pathlib.Path, required=True, help="Folder with the client's mods/")
    p.add_argument("--headlessmc", type=pathlib.Path, required=True, help="headlessmc.jar")
    p.add_argument("--java", default="java", help="Java that runs HeadlessMC")
    p.add_argument("--client-memory", default="4G")
    p.add_argument("--stay", type=int, default=60, help="Seconds to stay connected")
    p.add_argument("--quick", action="store_true", help="Flat world")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ to both sides")
    p.add_argument("--accept-eula", action="store_true")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work, home = a.server.resolve(), a.client.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    smoke.ensure_server(work)
    smoke.configure(work, quick=a.quick, overrides=a.overrides, extra="online-mode=false\n")
    if a.overrides:
        smoke.overlay.apply(home)
    (home / "options.txt").write_text(OPTIONS)
    server = client = None
    try:
        server = Game("server", ["bash", "run.sh", "nogui"], work, work / "join-server.log")
        report(f"Server ready after {wait_for(r'Done [(][0-9.]+s[)]! For help', 600, server):.0f}s")
        client = Game("client", ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 +extension GLX +render -noreset",
                                 a.java, "-Dhmc.xvfb.check=true", "-jar", str(a.headlessmc.resolve()), "launch",
                                 "--offline", "--jvm", f"-Xmx{a.client_memory}",
                                 "--game", f"--quickPlayMultiplayer {ADDRESS}", "neoforge", "1.21.1"],
                      home.parent, home / "join-client.log")
        report(f"Client joined after {wait_for(r'joined the game', 600, server, client):.0f}s")
        stay(a.stay, server, client)
        server.send("list")
        wait_for(r"There are 1 of a max", 30, server, client)
        report(f"Client stayed connected for {a.stay}s")
        server.send("stop")
        if server.proc.wait(timeout=180) != 0:
            raise RuntimeError(f"Server exit code {server.proc.returncode}")
    except BaseException:
        for game in filter(None, (server, client)):
            text = game.path.read_text(encoding="utf-8", errors="replace").splitlines()
            print(f"== Last lines of the {game.name} log", *text[-60:], sep="\n", flush=True)
        raise
    finally:
        for game in filter(None, (client, server)):
            game.stop()


if __name__ == "__main__":
    main()
