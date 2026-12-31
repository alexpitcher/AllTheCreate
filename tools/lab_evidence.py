"""Optional real-client evidence for the isolated lab, not part of the release pack."""
import math
import os
import pathlib
import re
import subprocess

POS = r"has the following entity data: \[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]"


class Evidence:
    def __init__(self, output, display_file):
        self.output = pathlib.Path(output)
        self.display_file = pathlib.Path(display_file)
        self.output.mkdir(parents=True, exist_ok=True)

    def display(self):
        # xvfb-run publishes the display number just before launching Java.
        value, authority = self.display_file.read_text().splitlines()
        if not re.fullmatch(r":\d+", value):
            raise ValueError("Invalid virtual display")
        if not pathlib.Path(authority).is_file():
            raise ValueError("Missing Xvfb authentication file")
        return dict(os.environ, DISPLAY=value, XAUTHORITY=authority)

    def screenshot(self, name):
        subprocess.run(["scrot", "--overwrite", str(self.output / (name + ".png"))],
                       env=self.display(), check=True, timeout=15)

    def position(self, ask, server, client):
        match = ask("data get entity @p Pos", POS, 30, server, client)
        return tuple(map(float, match.groups()))

    def walk(self, ask, server, client):
        # No server-side teleport is used to demonstrate motion. The assertion reads
        # authoritative coordinates after real keyboard input in the actual client.
        before = self.position(ask, server, client)
        env = self.display()
        windows = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--name", "Minecraft"],
                                          env=env, text=True, timeout=10).split()
        if len(windows) != 1:
            raise RuntimeError("Expected exactly one visible Minecraft window")
        subprocess.run(["xdotool", "windowfocus", "--sync", windows[0]], env=env, check=True, timeout=10)
        try:
            subprocess.run(["xdotool", "keydown", "w", "sleep", "3", "keyup", "w"],
                           env=env, check=True, timeout=15)
        finally:
            subprocess.run(["xdotool", "keyup", "w"], env=env, timeout=5)
        after = self.position(ask, server, client)
        distance = math.hypot(after[0] - before[0], after[2] - before[2])
        if distance < 0.5:
            raise RuntimeError(f"Real client did not move horizontally ({distance:.2f} blocks)")
        return distance

    def recordings(self, process_for):
        for side in ("server", "client"):
            try:
                pid = process_for(side)
                if not pid:
                    continue
                subprocess.run(["jcmd", str(pid), "JFR.dump", "name=atclab",
                                "filename=" + str(self.output / (side + ".jfr"))],
                               check=True, timeout=30)
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"Flight recording {side} unavailable: {exc}", flush=True)

    def best_effort(self, name):
        try:
            self.screenshot(name)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"Screenshot {name} unavailable: {exc}", flush=True)
