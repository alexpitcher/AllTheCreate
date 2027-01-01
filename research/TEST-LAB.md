# Dedicated Minecraft test lab (first slice)

Status: experimental source; real game run and host commissioning not yet validated. See #119 and the performance benchmark in #111. Do not use a production server or world.

The first slice adapts the pattern of [GT New Horizons' dual client/server test workflow](https://github.com/GTNewHorizons/DreamAssemblerXXL/blob/master/.github/workflows/modpack-test.yml): run a real client, exercise actual input, check the server's observation, record screenshots, JUnit and profiling evidence. It uses our existing NeoForge 1.21.1 join harness, not GTNH's 1.7.10 binaries. It does not change the standard GitHub CI jobs' assertions or release eligibility.

## Run on an isolated disposable test host

Use a Linux x86-64 test VM with an independently verified estate-denial boundary; allocate at least 24 GB RAM to the runtime container, with additional host headroom. Docker (local daemon), Python 3.12, Git, jq, curl, zstd, Java 21 and Java 25 are required. The VM must have permitted outbound upstream downloads during preparation and no production shares/credentials. Do not run on a public-repository Actions runner or an everyday workstation.

Check out and independently review the **exact** commit of this repository. Do not execute this controller for an arbitrary pull request or expose it as a shell service. Use an operator-owned mode 0700 directory outside the repository. Provide the authorized CurseForge key in the environment only; never put it in a command line, git or a log. Accept the Minecraft EULA before executing.

```sh
export JAVA_HOME_21_X64=/path/to/jdk21
export JAVA_HOME_25_X64=/path/to/jdk25
# Provide CURSEFORGE_API_KEY through the approved private mechanism.
install -d -m 700 "$HOME/atc-lab"
python3 tools/lab.py --ref "$(git rev-parse HEAD)" \
  --lab-dir "$HOME/atc-lab" --accepted-reviewed-code --accept-eula --quick
```

Omit `--quick` for normal terrain; use `--stay 1800` for a longer private test. For the 16 GiB server / 6 GiB client comparison on a sufficiently large isolated VM, e.g.:

```sh
python3 tools/lab.py --ref "$(git rev-parse HEAD)" \
  --lab-dir "$HOME/atc-lab" --accepted-reviewed-code --accept-eula \
  --server-memory-gb 16 --client-memory-gb 6 --container-memory-gb 32 \
  --cpus 8 --seed -7564885385557013715 --view-distance 8 --simulation-distance 6 --stay 1800
```

The resource checks reserve at least 4 GiB for non-heap allocations inside the shared runtime and a further 2 GiB of currently available VM memory. Choose a CPU limit that exists on the VM and hold all settings constant across baseline and candidate. The existing quick test defaults remain unchanged. `settings.json` records the requested settings; `evidence/performance.json` includes GC, console latency (not MSPT), freeze-recorder responsiveness and the completed JEI plugin callbacks (not exclusive CPU time). The client still only performs the existing scripted checks and keyboard probe; a 30-minute stay is not automatically a 30-minute exploration benchmark. The first run requires a working download connection and the exact pinned game versions. The client is launched by its exact installed version, so it needs no network. The lab fails if either actual loader differs from the manifest.

## What the run does

- One exclusive filesystem lease per lab directory; unique run ID and bounded phase timeouts. Archive the exact reviewed Git commit, not a dirty working tree or Git credentials. Refuse links in the source archive.
- Prepare client and server installs before downloading mods. Cache launcher/base game/install images outside the per-run work directory, keyed by source install inputs. Build the exact compatibility mod in a separate container. Download third-party files via existing authorized, hash-verifying tools; key only for the CF downloader. Do not cache or redistribute downloaded mods.
- Run both games inside a single bounded, non-root, capability-dropped Docker container with `--network none`; clients use loopback. Real Xvfb client joins the village and sends actual keyboard input; authoritative server position must move horizontally by at least half a block. Existing recipe, airship, village and UI checks remain. No claim of human-level gameplay or GPU performance.
- Keep screenshots, stage durations, JUnit, logs, and best-effort startup-to-join JFR recordings under the private run directory. Profiling is diagnostic and affects timing. No release eligibility artifacts are emitted.
- On normal failure/cancellation, remove only containers labeled with the exact generated run ID and delete disposable game and source directories. If the host loses power or the process receives SIGKILL, manually inspect the exact labels and stale run; the lease automatically releases, but cleanup is not guaranteed for that case.

The hosted workflows remain authoritative until a real full-pack run passes and the lab is independently reviewed. `report.json` and `junit.xml` indicate pass/fail; even a missing stage is a failure. Never publish raw lab evidence or mods; only explicitly sanitized results may leave the private VM.

## Follow-ups

- Real host commissioning, fresh negative-network tests, exact approved access and custody, and first authorized full-pack soak. No actual deployment performed by this PR.
- Semantic client controller for deterministic multiple players, screenshots at specific steps and real interactive tests. Current X11 input probe can fail if Minecraft presents a GUI, or walking is blocked; it must fail, not pretend a teleport demonstrates user input.
- Test actual distributable artifacts (Prism imports and server ZIP); compare their fingerprints with the runtime. Add scenario fixture snapshots, parallel cases and restart/upgrade tests.
- Private job queue with bounded leases, deduplication / cleanup across controller death, result history and A/B profiling on fixed hardware. No arbitrary untrusted refs.
- Impact-based CI selection with shadow validation, per #119.

## Playability evidence: exploration route

For a separately commissioned, approved lab with at least 30 GiB host memory available
and 16 GiB server / 6 GiB client heap, use a fresh checkout and disposable run:

```sh
python3 tools/lab.py --ref "$(git rev-parse HEAD)" \
  --lab-dir "$HOME/atc-lab" --accepted-reviewed-code --accept-eula \
  --server-memory-gb 16 --client-memory-gb 6 --container-memory-gb 28 \
  --cpus 8 --seed -7564885385557013715 --view-distance 8 --simulation-distance 6 \
  --stay 1800 --terrain-route
```

The route uses one actual connected client and three deterministic 768-block hops from
the village. Each must become loaded and remain connected for 45 seconds, then the
client returns for the existing village/airship/UI checks. This is chunk-loading stress
by teleport, **not** evidence of human flying or GPU FPS. The lab's separate actual
keyboard movement assertion remains. The manually dispatched Combined performance
run also uses this route; the quick CI jobs retain their existing time budgets.

Each benchmark captures vanilla rolling mean/P50/P95/P99 MSPT via `tick query`, the
sample size and phase; don't merge percentiles into a fake whole-run percentile.
`playability_evidence` is a conservative **proposed diagnostic**: three completed
waypoints, three nonempty samples per phase, settled mean <= 50 ms / P95 <= 100 ms,
terrain mean <= 100 ms / P95 <= 250 ms, no recorder events >= 5s on either side,
JEI completed without a plugin exception, and the game run itself succeeded. Startup
is deliberately included in the freeze check and may fail even when settled play
is good. This is not a release promotion, and does not prove full survival,
Multiplayer load, GPU rendering, machines, trains, or colony persistence.

### Collector and allocation comparisons

Performance joins use Java 21 G1 by default rather than the short CI ParallelGC
configuration. The lab supports `--collector g1` (default) and
`--collector parallel` for a controlled comparison. Do not compare different
host, heap or seed and attribute the change to GC. The client does not use a
fixed NewRatio in G1 mode, and performance runs no longer request an artificial
full collection after play. Recorder interval allocation-rate and heap samples
are included in performance.json; they are not continuous allocation profiling.

## Post-main single-player flight (GPU lane)

The beta.99 Windows playtest on a mobile RTX A4000, i7-11850H and 16,096 MiB
heap reached a world and was closed normally. The log had 22 server-backlog
warnings, including one of about 24 seconds, and a 90% heap warning. These
are backlog reports, not measurements of individual tick length. The owner's privately supplied Spark profile is a manual comparison, not the
automated benchmark's baseline; do not commit the raw player log or profile.

The new lane reuses the combined client and test-only KubeJS creative flight.
It starts in a fresh, normal-terrain single-player world, flies for 30 minutes,
records the exact settings/commit, sampled FPS, player positions, integrated
server tick progress, backlog warnings, stalls, heap and GC/allocation evidence.
The Spark command starts at exploration and stops with `--save-to-file`; JFR
captures the actual game JVM from menu onward, and is dumped best-effort on
failure. Both are private files: open the `.sparkprofile` in Spark's viewer
manually and `.jfr` in JDK Mission Control. Do not automatically upload them
or report sampled FPS as frame-time percentiles. Profiling changes timing.

### GPU worker commissioning (not a production runner)

Do **not** install a GitHub self-hosted runner on a production media server or
run this on a host with estate access, secrets or mounted media. A Windows
desktop's GPU passthrough alone does not make Linux Docker/X11 GPU rendering
available. Commission a separate disposable Linux VM with at least 32 GiB RAM,
an NVIDIA GPU assigned to it, a matching supported NVIDIA driver and NVIDIA
Container Toolkit, Java 21/25, Docker, and the prerequisites above. No shared
credentials, production mounts, host Docker socket inside the game, or access
to the estate. Independently verify the network boundary before any mod runs.

Provision a **dedicated**, authenticated hardware NVIDIA Xorg display `:99`
with a 1920x1080 screen, no TCP listener, and a private operator-owned mode
0600 Xauthority file. Do not expose a normal desktop display. Confirm that the
container's OpenGL context works with the NVIDIA runtime on this display; the
game's own renderer line must contain NVIDIA, otherwise the GPU run fails
rather than falling back to Xvfb/llvmpipe. GPU access is granted only to the
isolated single-player runtime, whose network is disabled. An actual
commissioned hardware run is still required.

From a clean reviewed checkout, after providing the CF key and JDK paths as above:

```sh
python3 tools/lab.py --ref "$(git rev-parse HEAD)" --lab-dir "$HOME/atc-lab" \
  --accepted-reviewed-code --accept-eula --singleplayer --gpu-xauthority "$HOME/atc-x99.auth" \
  --seed -7564885385557013715 --view-distance 12 --simulation-distance 12 \
  --stay 1800 --client-memory-gb 16 --container-memory-gb 24 --cpus 8
```

This is a fixed baseline preset (1080p window, fancy, 120 FPS cap, mipmaps 4,
clouds off, no deliberately enabled shaders), not necessarily the owner's
exact settings. Omit `--gpu-xauthority` for a software diagnostic; don't compare
its FPS against GPU runs. Physical VM memory needs to cover the entire
container plus OS headroom.

### Private post-main CI

After the host and a manual flight pass commissioning, schedule this command
from a dedicated operator-owned checkout with a private systemd timer or CI
job (e.g. every 2 minutes; one process/lease at a time):

```sh
python3 tools/main_flight.py --lab-dir "$HOME/atc-lab" --trust-reviewed-main --accept-eula \
  --gpu-xauthority "$HOME/atc-x99.auth" --heap 16 --container-memory 24 --cpus 8 \
  --seed -7564885385557013715 --distance 12 --explore 1800
```

The trust flag explicitly requires the repository's main branch to contain
only operator-approved reviewed code. Restrict write access and enforce that
policy before enabling the timer. The coordinator fetches only the public main
branch, checks out its exact SHA in a disposable worktree, and calls the same
isolated lab. It records one attempt (including failures) per observed SHA;
newer pushes during an existing run are coalesced to the newest main head on
the next poll. `--retry` deliberately reruns a previously attempted SHA. No GH
token is necessary; the CF key is scoped to the downloader as in the manual lab.
No public workflow or PR can invoke a local shell or enqueue an arbitrary ref.
The scheduler must retain the private environment and not run on a shared
production host.

Read `runs/<run-id>/settings.json`, `report.json`, `junit.xml`, and
`evidence/{single.json,profiles/,logs/}`; the worker's per-SHA markers live in
`main-flight/`. Leave the quick PR, merge and release gates unchanged. Establish
a real baseline on this worker before adding regression thresholds against
that baseline. The 8-GiB hosted single-player limit file does not apply to
a 16-GiB GPU run. If the worker is not commissioned, neither a marker nor a
software-only run is evidence of GPU success.

For an existing Windows GPU/media host without GPU reassignment, see the [native Prism worker](WINDOWS-FLIGHT.md).
