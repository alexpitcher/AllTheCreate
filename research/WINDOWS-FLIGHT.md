# Native Windows Prism flight worker (shared GPU)

**No nested VM, Windows Sandbox, Hyper-V or GPU reassignment.** This is a native
Windows 11 desktop worker for a host that also serves media. Prism launches the
actual full pack using the existing GPU driver and a dedicated interactive user
session. The Linux lab remains an alternative, not a dependency.

The stable reviewed controller polls main and consumes only the exact SHA's
successful Combined compatibility push artifact. It downloads the pinned files
from the artifact's recorded sources, checks length and both hashes, extracts
the included atccompat and overrides, and places them in a disposable input
directory. No stale-release fallback, no arbitrary PR, no automatic execution
of a repository checkout on the media host. Documentation-only main pushes
without a Combined artifact are deferred; subsequent pack-affecting pushes
take precedence. A private scheduled task launches the game as a different
local standard account; the controller alone has the CF/Actions/Plex credentials.

## Commissioning checklist

This is **not** a VM security boundary. A local Windows user and Job Object do
not provide the security of a hypervisor. The third-party game code must not
have access to the estate, production media, other users' credentials or Plex
control APIs. Independently verify the restrictions below before setting
`--commissioned`; if this cannot be achieved, do not run on a production host.

1. Create a dedicated local standard user, e.g. `ATCFlight`, no administrator
   membership, no privileged service or credential access. Deny access to media,
   Plex data/configuration, controllers' profiles, SSH keys, mapped drives,
   shared folders and all other private data. Use a separate controller account
   and private ACLs. Ensure the test user can only read the reviewed scripts,
   pinned offline base and staged input, and modify its private scratch and
   its per-run evidence directory. Keep the controller's credentials solely in
   its own profile/secret manager. No task or process command line may hold tokens.
2. Implement **user-wide** inbound/outbound network denial for the dedicated
   account SID, covering every executable, IPv4/IPv6, UDP/TCP, local subnet and
   loopback. Use approved per-user Windows Filtering Platform policy. Windows
   Defender Firewall supports a LocalUser SID filter, but do not assume a
   program-only rule or an unverified LocalUser rule blocks loopback or child
   processes. Verify from the worker session that known-live estate canaries,
   Internet and local Plex endpoints are unreachable, and test child processes,
   SMB, UDP and IPv6 as well. Verify the same endpoints are reachable under the
   controller account. If the loopback denial cannot be enforced, stop. Do not
   alter global firewall policy or disable Windows security. The worker repeats
   TCP and ACL canary tests every invocation and fails closed. The owner must
   supply a known-existing protected file with access denied (not a real secret).
3. Provide an **actual native 1920x1080 virtual monitor** in the Windows VM:
   use an already approved/signed indirect display driver (IDD), or a dummy
   display on the passed-through GPU if the hardware arrangement allows it.
   Configure Windows Display Settings to use that screen as the test desktop.
   Keep the dedicated account logged on in its interactive session. Do not
   install unsigned drivers or change GPU passthrough. An ordinary disconnected
   RDP session, a Session 0 service or a Microsoft Basic Render Driver is not a
   benchmark display. Confirm native NVIDIA OpenGL with Minecraft itself; the
   worker verifies the actual framebuffer and renderer, not just the PCI device.
4. Prepare a separate, reviewed base folder (operator-owned, read-only to the worker):
   
   ```text
   C:\ATC\base\
     prism\prismlauncher.exe    (portable Prism release distribution)
     jdk\bin\javaw.exe        (trusted full Java 21 JDK including jcmd.exe)
     data\accounts.json       (one licensed, operator-created offline account)
     data\instances\atc-ci\mmc-pack.json
     data\instances\atc-ci\instance.cfg
     data\instances\atc-ci\minecraft\
     data\assets\
     data\libraries\
     data\meta\               (as required by Prism)
   ```
   
   With an owned Minecraft account, use Prism's supported sign-in and offline
   account feature to configure a separate launcher data directory. Cache the
   exact Minecraft/NeoForge versions, libraries and full assets using a clean
   empty NeoForge instance (no third-party mods), preferably on a preparation
   machine. Remove all online account entries and credentials from the base,
   leave only the authorized offline account, remove any worlds/mods/logs/configs
   from the test instance, and confirm Prism can launch it with networking
   denied using `--dir <data> --launch atc-ci --profile <offline-name> --offline`.
   No authentication bypass; if the installed Prism version cannot launch the
   authorized offline account without network, stop and fix the base.
   The worker verifies component versions, an empty game directory and the absence
   of online account entries. Repeat base commissioning when NeoForge changes.
5. Install Python 3.12 and GitHub CLI for the controller. Use a private
   read-only Actions artifact credential (GitHub CLI) and authorized
   `CURSEFORGE_API_KEY` and `ATC_PLEX_TOKEN` in the controller's environment.
   Do not store token values in Git, scheduled task arguments, game folders or
   evidence. The worker account uses separately installed Python 3.12 and no
   secrets. Verify that the controller can query Plex's localhost sessions API.

## Register the interactive native task

Run these example commands under authorized administrator supervision after the
account, ACL and display work. Replace paths, account, offline profile and
canaries with independently verified local values. The scratch directory must
grant its worker modify permission and its controller cleanup permission;
the state directory grants the worker read only, with write explicitly granted
per-run to evidence. Do not grant the worker modify on controller scripts or
requests. Set private ACLs on the base and state before registration.

```powershell
$Worker = "$env:COMPUTERNAME\ATCFlight"
$Python = 'C:\Program Files\Python312\python.exe'
$Script = 'C:\ATC\reviewed\tools\windows_flight_guest.py'
$Args = '"' + $Script + '" --base "C:\ATC\base" --state "C:\ATC\state" --scratch "C:\ATC\scratch" --profile "ATC-CI" --canary "<known-live-IPv4>:443" --canary "[<known-live-IPv6>]:443" --protected "C:\ATC\protected\canary.txt"'
$Action = New-ScheduledTaskAction -Execute $Python -Argument $Args
$Principal = New-ScheduledTaskPrincipal -UserId $Worker -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 65)
Register-ScheduledTask -TaskName 'AllTheCreate-Flight' -Action $Action -Principal $Principal -Settings $Settings
```

Keep the worker logged in; the controller must have only the necessary
permissions to start/end/query this exact task. No trigger on the guest itself:
the controller owns scheduling and admission. The worker joins itself to a
Windows Job Object with kill-on-close, no breakaway, hard CPU cap, process and
commit-memory limits, before starting Prism. Job setup failure stops the run.

## Controller command

Keep an independently reviewed, pinned installation of these tools, not a
self-updating clone executing main on the host. Schedule this command in the
controller's own account every two minutes, with no overlapping instances:

```powershell
python C:\ATC\reviewed\tools\windows_flight.py --base C:\ATC\base --state C:\ATC\state --scratch C:\ATC\scratch --worker-sid S-1-5-21-REPLACE --accept-eula --commissioned --heap 8 --job-memory 12 --reserve 3 --cpu-percent 55 --seconds 1800
```

The default is 8 GiB heap, 12 GiB job commit cap, at least 3 GiB free for the
host, and 55% CPU cap. This is a **starting configuration**, not a proven
minimum or the owner's 16 GiB laptop baseline. Increase only after measured
headroom. Admission checks all Plex playback, not just transcodes; unavailable
or unauthenticated API is treated as busy. While the run executes, the controller
checks playback and available RAM every ten seconds; any active session, API
failure or reserve breach stops the exact task, and the same SHA can be retried.
It never stops Plex, changes its settings, installs a driver, or reassigns PCIe.

The test uses the same test-only KubeJS flight, fixed seed, native renderer,
1920x1080 framebuffer, 12-chunk view/simulation distance, 120 FPS cap, Spark
local save and Java Flight Recording. Official Prism, not a fake launcher.
Results, partial log/metrics and profiles stay private. Per-SHA marker and
controller outcome are under state; `--retry` deliberately reruns.
If a controller crash leaves `active.json`, inspect the recorded run, ensure the
exact task is Ready and its job children gone, recover any evidence and remove
only that run's request/stage/scratch and active marker. No global process kills.

## Commission the real run

- Test the ACL and network denial with a harmless probe; verify the local
  desktop and RTX renderer on a clean instance, then do a 30-second flight.
- Verify retained Spark and JFR files open, result JSON matches the SHA, and
  GPU is NVIDIA with the expected framebuffer; verify no mods/worlds retained.
- Test a fake or actual known playback session and low-memory admission without
  interrupting a real stream; verify bounded cancellation kills all job children.
- Then do the 30-minute baseline, compare like-for-like settings/hardware and
  enable the controller timer. No timings or CI success are claimed until this
  native Windows acceptance passes.

References: Microsoft Learn [Indirect Display Driver](https://learn.microsoft.com/windows-hardware/drivers/display/indirect-display-driver-model-overview),
[Job Objects](https://learn.microsoft.com/windows/win32/procthread/job-objects),
[NetFirewallRule](https://learn.microsoft.com/powershell/module/netsecurity/new-netfirewallrule);
[Prism CLI](https://prismlauncher.org/wiki/getting-started/command-line-interface/).
