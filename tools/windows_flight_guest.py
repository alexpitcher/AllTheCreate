"""Native Windows desktop worker; launched by its own restricted interactive task.

This is not a VM or a security boundary. Commission per-user network denial
(including loopback) and NTFS access restrictions before enabling the task.
"""
import argparse
import configparser
import csv
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid

import single
import logcheck

GIB = 1024 ** 3


def restrict_job(memory, cpu):
    """Put this process and all descendants in a non-breakaway, kill-on-close job."""
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", w.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", w.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in ("ReadOperationCount", "WriteOperationCount",
                    "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IO),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class CPU(ctypes.Structure):
        _fields_ = [("ControlFlags", w.DWORD), ("CpuRate", w.DWORD)]

    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.CreateJobObjectW.restype = w.HANDLE
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.SetInformationJobObject.restype = w.BOOL
    k.GetCurrentProcess.restype = w.HANDLE
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.AssignProcessToJobObject.restype = w.BOOL
    handle = k.CreateJobObjectW(None, None)  # non-inheritable unnamed handle
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = Extended()
    # JOB_MEMORY | KILL_ON_JOB_CLOSE | ACTIVE_PROCESS; no breakaway flags.
    limits.BasicLimitInformation.LimitFlags = 0x200 | 0x2000 | 0x8
    limits.BasicLimitInformation.ActiveProcessLimit = 64
    limits.JobMemoryLimit = memory * GIB
    rate = CPU(0x1 | 0x4, cpu * 100)  # enable + hard cap
    if not k.SetInformationJobObject(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not k.SetInformationJobObject(handle, 15, ctypes.byref(rate), ctypes.sizeof(rate)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not k.AssignProcessToJobObject(handle, k.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    return handle  # intentionally retained until process exits; OS closes it


def current_sid():
    line = subprocess.check_output(["whoami.exe", "/user", "/fo", "csv", "/nh"], text=True, timeout=15)
    return next(csv.reader([line.strip()]))[1]


def verify_account(base):
    data = json.loads((base / "data/accounts.json").read_text(encoding="utf-8"))
    accounts = data.get("accounts", [])
    if len(accounts) != 1 or accounts[0].get("type", "").casefold() != "offline":
        raise ValueError("Base must hold exactly one operator-created licensed offline Prism profile")
    def credentials(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if ("token" in k.casefold() or "password" in k.casefold()) and isinstance(v, str) and v not in ("", "0"):
                    raise ValueError("Online credential in offline template")
                credentials(v)
        elif isinstance(value, list):
            for v in value:
                credentials(v)
    credentials(data)


def check_network(probes):
    for item in ["127.0.0.1:32400", "[::1]:32400", *probes]:
        host, port = item.rsplit(":", 1)
        host = host.strip("[]")
        try:
            with socket.create_connection((host, int(port)), timeout=3):
                pass
        except OSError:
            continue
        raise RuntimeError("Network denial failed for configured canary")


def check_protected(paths):
    for path in paths:
        try:
            with path.open("rb"):
                pass
        except PermissionError:
            continue
        raise RuntimeError("Protected file was accessible or missing; fix ACL commissioning")


def patch_cfg(path, settings):
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    # Prism uses flat Qt INI settings (with optional [General]).
    keys = {k.casefold() for k in settings}
    lines = [line for line in text.splitlines() if line.partition("=")[0].strip().casefold() not in keys]
    if not lines:
        lines = ["[General]"]
    # Insert into General rather than accidentally adding to a subsequent group.
    at = next((i + 1 for i, line in enumerate(lines) if line.strip() == "[General]"), 0)
    lines[at:at] = [f"{k}={v}" for k, v in settings.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def verify_components(path, deps):
    components = {c["uid"]: c["version"] for c in json.loads(path.read_text(encoding="utf-8"))["components"]}
    if components.get("net.minecraft") != deps["minecraft"] or components.get("net.neoforged") != deps["neoforge"]:
        raise ValueError("Prism base needs the exact Minecraft/NeoForge components for this pack")


def prepare(base, stage, work, settings):
    verify_account(base)
    data = work / "prism-data"
    shutil.copytree(base / "data", data)
    instance = data / "instances/atc-ci"
    verify_components(instance / "mmc-pack.json", settings["dependencies"])
    homes = [instance / name for name in ("minecraft", ".minecraft") if (instance / name).is_dir()]
    if len(homes) != 1:
        raise ValueError("Expected one clean Prism game directory")
    home = homes[0]
    for folder in ("saves", "mods", "logs", "crash-reports", "config", "kubejs"):
        target = home / folder
        if target.is_dir() and any(target.iterdir()):
            raise ValueError("Base must be an empty, unplayed NeoForge instance: " + folder)
    shutil.copytree(stage / "game", home, dirs_exist_ok=True)
    if not list((home / "mods").glob("kubejs-neoforge-*.jar")):
        raise ValueError("Pack needs KubeJS")
    script = home / "kubejs/client_scripts/atc_explore.js"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(single.script(settings["seed"], 25, 40, settings["seconds"]), encoding="utf-8")
    (home / "options.txt").write_text(single.options(settings["distance"], True), encoding="utf-8")
    (home / "config").mkdir(exist_ok=True)
    (home / "config/fml.toml").write_text("earlyWindowControl = false\n", encoding="utf-8")
    jdk = base / "jdk/bin"
    patch_cfg(instance / "instance.cfg", {"OverrideJavaLocation": "true", "JavaPath": (jdk / "javaw.exe").as_posix(),
              "OverrideMemory": "true", "MinMemAlloc": 512, "MaxMemAlloc": settings["heap"] * 1024,
              "OverrideJavaArgs": "true",
              "JvmArgs": "-Xlog:gc:file=atc-gc.log -XX:StartFlightRecording=name=ATC,settings=profile,disk=true,maxsize=256m,dumponexit=true,filename=atc-flight.jfr",
              "OverrideWindow": "true", "MinecraftWinWidth": 1920, "MinecraftWinHeight": 1080,
              "OverrideCommands": "true", "PreLaunchCommand": "", "PostExitCommand": "", "WrapperCommand": ""})
    return data, home


def game_pid(jcmd):
    result = subprocess.check_output([str(jcmd), "-l"], text=True, timeout=20)
    candidates = [line.split()[0] for line in result.splitlines()
                  if re.search(r"forgewrapper|net\.minecraft\.client\.main\.Main|BootstrapLauncher", line, re.I)]
    if len(candidates) != 1:
        raise RuntimeError("Cannot identify unique Prism game JVM")
    return candidates[0]


def flight(base, stage, work, output, settings, profile):
    data, home = prepare(base, stage, work, settings)
    launcher = base / "prism/prismlauncher.exe"
    jcmd = base / "jdk/bin/jcmd.exe"
    began = time.monotonic()
    log = home / "logs/latest.log"
    result = {"commit": settings["commit"], "success": False, "settings": settings, "launcher": "Prism"}
    start = None
    def read():
        return log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    try:
        # Offline account must have been created legitimately during base commissioning.
        with (output / "launcher.log").open("wb") as launcher_log:
            subprocess.Popen([str(launcher), "--dir", str(data), "--launch", "atc-ci", "--profile", profile, "--offline"],
                             stdout=launcher_log, stderr=subprocess.STDOUT, cwd=work)
        limit = began + 1000
        while time.monotonic() < limit:
            contents = read()
            if single.FAILED.search(contents):
                raise RuntimeError("Minecraft reported a crash")
            if "ATC MENU" in contents:
                result["renderer"] = single.hardware_renderer(contents)
            if "ATC EXPLORE" in contents:
                start = time.monotonic()
                break
            time.sleep(2)
        if start is None:
            raise RuntimeError("Prism did not reach exploration; inspect launcher/game log")
        result["renderer"] = single.hardware_renderer(read())
        display = re.search(r"ATC DISPLAY w=(\d+) h=(\d+)", read())
        if not display or tuple(map(int, display.groups())) != (1920, 1080):
            raise RuntimeError("Minecraft framebuffer is not the commissioned 1920x1080 preset")
        result["framebuffer"] = [1920, 1080]
        last, changed = None, time.monotonic()
        while time.monotonic() - start < settings["seconds"]:
            contents = read()
            if single.FAILED.search(contents):
                raise RuntimeError("Minecraft reported a crash")
            samples = single.states(contents.split("ATC EXPLORE", 1)[1])
            if samples and samples[-1] != last:
                last, changed = samples[-1], time.monotonic()
            if time.monotonic() - changed > single.HUNG:
                raise RuntimeError("No flight progress for 120 seconds")
            time.sleep(3)
        contents = read()
        sample_log = contents.split("ATC EXPLORE", 1)[1]
        samples = single.states(sample_log)
        result.update(single.flight_metrics(samples, sample_log))
        if len(samples) < 2:
            raise RuntimeError("Missing flight samples")
        first, end = samples[0], samples[-1]
        result.update(distance_blocks=abs(end["x"] - first["x"]) + abs(end["z"] - first["z"]),
                      world_ticks=end["ticks"] - first["ticks"], explored_seconds=round(time.monotonic() - start),
                      longest_stall_ms=max(m["stall"] for m in samples))
        if result["distance_blocks"] < settings["seconds"] or result["world_ticks"] <= 0:
            raise RuntimeError("No meaningful terrain exploration")
        logcheck.check_loader(contents, settings["dependencies"]["neoforge"])
        single.save_spark(home, output / "flight.sparkprofile")
        result["success"] = True
    except (Exception, SystemExit) as exc:
        result["error"] = str(exc)
    finally:
        contents = read()
        if "ATC EXPLORE" in contents:
            flight_log = contents.split("ATC EXPLORE", 1)[1]
            result.update(single.flight_metrics(single.states(flight_log), flight_log))
        try:
            pid = game_pid(jcmd)
            subprocess.run([str(jcmd), pid, "JFR.dump", "name=ATC", "filename=" + str(output / "flight.jfr")],
                           capture_output=True, check=True, timeout=45)
            if not (output / "flight.jfr").is_file():
                raise RuntimeError("JFR file missing")
        except Exception as exc:
            result["jfr_error"] = str(exc)
            result["success"] = False
        for src in (log, home / "atc-gc.log", home / "logs/atccompat-freezes.log", *home.glob("crash-reports/*.txt")):
            if src.is_file():
                shutil.copyfile(src, output / src.name)
        freezes = home / "logs/atccompat-freezes.log"
        result["allocation"] = single.allocation(freezes.read_text(errors="replace")) if freezes.is_file() else None
        temp = output / "result.tmp"
        temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        temp.replace(output / "result.json")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--profile", required=True, help="Operator-created offline Prism account")
    p.add_argument("--canary", action="append", required=True, help="Known reachable estate host:port to deny")
    p.add_argument("--protected", type=Path, action="append", required=True, help="Existing ACL-denied canary file")
    a = p.parse_args()
    if os.name != "nt":
        p.error("Native Windows only")
    request = json.loads((a.state / "request.json").read_text(encoding="utf-8"))
    id = str(uuid.UUID(request["id"]))
    run = a.state / "runs" / id
    stage, output = run / "input", run / "evidence"
    settings = json.loads((stage / "settings.json").read_text(encoding="utf-8"))
    if request["commit"] != settings["commit"] or current_sid() != settings["worker_sid"] or ctypes.windll.shell32.IsUserAnAdmin():
        raise RuntimeError("Wrong worker identity or request")
    # Check the actual interactive desktop, not an RDP software rendering adapter.
    if ctypes.windll.user32.GetSystemMetrics(0) < 1920 or ctypes.windll.user32.GetSystemMetrics(1) < 1080:
        raise RuntimeError("Commission the native 1920x1080 virtual monitor before running")
    check_network(a.canary)
    check_protected(a.protected)
    job = restrict_job(settings["job_memory"], settings["cpu_percent"])
    work = a.scratch / id
    work.mkdir(parents=True, exist_ok=False)
    try:
        flight(a.base, stage, work, output, settings, a.profile)
    finally:
        # Job handle intentionally stays open until this process exits. Descendants
        # are terminated by Windows, including if the controller ends the task.
        _ = job


if __name__ == "__main__":
    main()
