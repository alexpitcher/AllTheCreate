# How we check a pack

For the experimental dedicated runner and real-client evidence, see [test lab](TEST-LAB.md).

Use the same files on a fresh, disposable runner. A server alone cannot catch broken rendering, assets or client-only mixins.

- [Packwiz](https://github.com/packwiz/packwiz) separates versioned metadata from downloaded files. Our existing JSON locks use the same principle. Combined dependencies are independently pinned because source manifests disagree. Keep download credentials away from game processes, and never upload a mods directory.
- [HeadlessHQ runtime tests](https://github.com/headlesshq/mc-runtime-test/tree/5.1.0) exercise a real client under Xvfb. The client job runs offline with assets. It selects NeoForge by Minecraft version, so compare the actual loader in the log with the dedicated server before a release. A client world load does not establish multiplayer interoperability.
- [NeoForge 1.21.1 GameTests](https://docs.neoforged.net/docs/1.21.1/misc/gametest/) use fixtures and tick-based assertions. Our initial in-world regression is a server command test which places a Create casing and checks its exact position after a clean restart. The next fixtures should test a powered shaft and processing recipe, rail topology across multiple seeds, and Caretaker status in a disposable colony. Require a nonzero test count before using GameTest results as a gate.
- [PackTest Runner](https://github.com/marketplace/actions/packtest-runner) is an example of datapack checks. An independent vanilla datapack runner cannot cover our loader or mixins. Run those checks under the pack.

## Reproduce

Use Python 3.12, Java 21 and a fresh working tree. Read the Minecraft EULA before running a server. Provide the CurseForge key only to the downloader.

```sh
python -m unittest discover -s tests -v
python tools/pack.py validate
python tools/combined.py validate
python tools/combined.py public
CURSEFORGE_API_KEY="$LOCAL_CF_KEY" python tools/combined.py curseforge
unset LOCAL_CF_KEY CURSEFORGE_API_KEY
python tools/smoke.py --work .test-server --accept-eula --overrides --checks tests/ingame/base.json tests/ingame/combined.json
python tools/logcheck.py .test-server/smoke-initial.log --baseline tests/baseline/server.txt
```

Check logs for registry, mixin and recipe failures even after a clean boot. Record rejected mods and why. Before sharing a release, test client join, the actual user-facing installer, a copy of an older save, and play long enough to exercise a working network. Measure sustained tick times on representative hardware before drawing performance conclusions. CI worlds and admin shortcuts must stay out of production.

For a separate local trial of Better Villagers and Villages, put the file specified in [manual.json](manual.json) in manual-mods and run `python research/manual.py` after downloading the other files, before starting the disposable server. Its SHA-1 is verified locally.

Create Modern Tech 1.1.0 failed during network registration when a dedicated server loaded ClientPacketHandlers ([run](https://github.com/alexpitcher/AllTheCreate/actions/runs/52839281274)). We pin 1.2.0, whose changelog says it fixes that. The `moderntech` profile checks it.

## Integration work

See [overrides](../overrides/README.md) for where changes go and how to test them. [INTEGRATIONS.md](INTEGRATIONS.md) lists the links between mods we have added. The files in `tests/baseline` list the data errors the unmodified pack already produces (recipes, loot tables, advancements, tags and data maps). They are the starting backlog: a new line fails CI, and a fix should delete its line. The check reads only those message types; mixin, registry and tick-time problems still need a person to read the log.

## Inventory artifacts

Server runs upload an `inventory-<profile>` artifact for planning changes. Start here before adding or integrating a mod.

| File | Contents | Source |
|---|---|---|
| `registry.csv` | entity types, items, blocks, fluids, effects, biomes, structures and more | the running server (`/neoforge dump registry`) |
| `mods.csv` | mod IDs, versions and JARs, including nested ones | JAR metadata |
| `recipes.csv` | recipe type, inputs, outputs | JAR data, before load conditions |
| `tags.csv` | tag members | JAR data |
| `data-errors.csv` | current load errors | server log |
| `config/`, `world/serverconfig/` | every generated mod config | the test server |

```sh
gh run download <run-id> -n inventory-combined
```

## Check the full pack before merging

[Combined compatibility](https://github.com/alexpitcher/AllTheCreate/actions/workflows/combined.yml) needs the CurseForge key, so GitHub always runs `main`'s copy of it, never the pull request's.

- **Automatic:** a quick check on a flat world runs alongside Compatibility on every pull request from this repository that changes the pack, and reports back as the `Full pack` status. Forks are not checked.
- **By hand:** run it for any pull request, with terrain generation and a restart:

```sh
gh workflow run combined.yml -f pr=28               # add -f quick=true to skip terrain and restart
gh workflow run combined.yml                        # main
gh workflow run client.yml                          # main: a client opens a single-player world
```

How the key stays away from code under test: the job downloads mods with `main`'s tools and takes only JSON pins from the pull request. The pull request's own code (the `atccompat` build, `tools/full_check.sh` and the game) runs in containers that receive no key, token or access to other processes. No downloaded mod is cached or uploaded. Two consequences:

- A change to `combined.yml` or to the downloader takes effect only after it is merged.
- The check runs on the merge of the pull request with `main`, so a pull request with conflicts fails straight away.

The key lives in the `curseforge` GitHub environment, which only `main` may use, so a workflow on another branch cannot read it. Every job that needs the key must have `environment: curseforge` and run on `main`. Do not add the key as a repository secret, which every branch could read. Code merged to `main` can still use the key, so review workflow changes with that in mind.

## Client join

`tools/join.py` starts a dedicated server and an automated client ([HeadlessMC](https://github.com/headlesshq/headlessmc)) at the same time, takes the player to a generated village, and fails if the player is disconnected, either side stops, or no villager is there. `tools/client_box.sh` runs both in a container without credentials.

- **Every pull request:** the exploration and network profiles on a flat world, 30 seconds in the village.
- **Pull requests that change `tools/`, `compat/`, `overrides/` or the mod lists:** the full pack with that pull request's mods on both sides, as the `client` part of Combined compatibility. It stays 75 seconds in a village of Settlements villagers, which is what crashed the server in issue 27. During that time an airship must appear without freezing the server for 10 seconds, and each command in `tests/ingame/client.json` must open its screen on the client.
- **By hand:** a manual combined run joins with normal terrain. `client.yml` opens a single-player world and checks for new data errors.

Rendering is by software (Mesa), so this says nothing about frame rate or how things look. `join-gc.log` in the diagnostics shows each side's memory use.

## In-game checks of the full pack

`tests/ingame/combined.json` runs from the server console, without a player. Besides fuels and recipes it checks:

- **Generators.** A Crafts & Additions alternator powers a New Age energiser, a TFMG accumulator and a Data Center, and a New Age generator charges a Crafts & Additions accumulator. The alternator hands its power out unevenly, so the Data Center has an alternator of its own.
- **Colony Caretaker.** `/autocolony spawnat`, a command of Autonomous Colonies, founds a colony with a town hall and one citizen without a player. Caretaker must read, list and feed it. `tools/caretaker.py` then checks that Caretaker's own settings are still the inactive defaults. MineColonies logs two harmless "fakeplayer" warnings.
- **Tick time.** Every `tick sprint` step prints the milliseconds per tick, and the run's summary lists them. On 2026-12-31 an empty flat world took 2.1 to 4.5 ms per tick, and 6.1 ms with one new colony; the limit for a smooth 20 ticks per second is 50. These runners differ, no player is on and nothing is built, so use the numbers to compare runs, not to size a server.

Not covered: a colony that builds, and Power Grid's own network. Power Grid logs `no powergridNative7` at startup, which only means that its faster native solver is off.

## Normal terrain

`tools/terrain.py` is the `terrain` part of a manual run of Combined compatibility (see above). It makes a new normal world and generates patches of 8 by 8 chunks in the Overworld, the Nether and the End, far apart so that they meet different biomes and structures. It fails if the server stops, or if a chunk never finishes. The seed is always the same, so a failure can be repeated. It does not check that terrain looks right, and it does not restart the world.

It does not run by itself, because it takes about four minutes. Its first run with every mod, [52934974807](https://github.com/alexpitcher/AllTheCreate/actions/runs/52934974807), generated all 384 chunks and was then stopped by the time limit. Rota Roads alone plans its roads around spawn for a minute, which it does on every new normal world.

## Overhead wires

The `wires` job plans a railway from the server console, once each for seed 431902 (1500 blocks around spawn) and seed 7 (700 blocks). It builds everything in that radius and fails if a hop failed, a main line ends nowhere, two lines share one exit, or the saved chunks hold no track or no Pantographs & Wires equipment. It needs no player. Two traps: `/railway build` does nothing until `/railway rescan` has finished planning, and grid stations (`useVillageNodes = false`) planned none on this seed. Infinite Railways puts wires on main lines only by default.

## Upgrading an existing world

[Upgrade and rollback](UPGRADES.md) is a check to run by hand before a release or a risky change.

## Time limit

Nothing that runs on push, pull request or schedule may take more than four minutes, and each such job has a timeout. The one exception, set by Alex on 2026-12-30 in issue 19, is the full-pack client join on pull requests that change the pack: eight minutes, because loading the client alone takes almost three. Regular runs of the combined pack therefore boot once on a flat world.

A pull request that changes `compat/` or `manifest.json` rebuilds `atccompat`. That takes about 10 seconds with the Gradle folder that `main` caches and over a minute without it. Only pushes to `main` save that folder, so a pull request cannot change what others build with. The "Full pack" status says "Ran out of time" when the limit stopped the job.

## Which jobs a change needs

`tools/impact.py` works out which Compatibility jobs a pull request can affect. **It only reports.** Every job still runs, and the `impact` job, which gates nothing, writes the comparison in the run's summary and keeps it as an artifact. It warns when a job failed that the plan would have skipped.

- A changed profile selects the jobs of the profiles whose mods differ in `manifest.json` or `lock.json`. The lock lists every mod a profile installs, so a changed dependency counts too.
- A changed tool selects the jobs that use it, directly or through an import. A datapack or mixin selects the profiles that have the mod it is for, from `tests/namespaces.json`. If that file is older than a profile's lock, the profile is always selected. Run `python tools/impact.py namespaces` after changing a profile.
- A path that no rule knows selects every job.
- `smoke (core)`, `smoke (network)` and `join (exploration)` are always selected, so no plan is empty.
- The full-pack check is not part of this. Runs on `main`, by schedule and by hand are always complete.

Replayed on 2026-12-31 over 151 earlier pull request runs, one of them incomplete: the plans would have skipped something in 57 runs and saved 1,395 of 4,547 runner minutes (31%). Sixteen of the 17 failed runs have a complete comparison. In 13 of them every job was selected, so they prove nothing. In the other three, two failures would still have been caught, and one would have been hidden: `join (packages)` in [run 52914164349](https://github.com/alexpitcher/AllTheCreate/actions/runs/52914164349), a dropped download that the change did not cause. Downloads are now tried three times.

Two caught failures are too few to skip jobs on. Before doing that, collect reports from new pull requests, including failures in runs where the plan leaves jobs out, and look into every warning. A required check that is skipped counts as passed on GitHub, so a skipping version also needs one last job that compares the plan with what ran.

## Compatibility mod

[`compat/`](../compat) builds `atccompat`, our own small mod for problems between mods. Every CI game installs it.

Its one fix: Rota Roads 2.6.0 looks up biomes outside the region being generated. `WorldGenRegion.getChunk` threw even though the caller treats the chunk as optional, and Minecraft built a crash report for each throw, which stalled the server until the watchdog killed it (runs [52839716485](https://github.com/alexpitcher/AllTheCreate/actions/runs/52839716485) and [52842181363](https://github.com/alexpitcher/AllTheCreate/actions/runs/52842181363)). The mod returns no chunk for optional lookups, so Minecraft takes the biome from the world's biome source. The first time it does so, it logs `ATC compat:` with the caller's stack.

Build it locally with Gradle 8.10.2 and Java 21: `gradle -p compat build`. A real server and its players need the JAR too; the client pack and the server files of a release include it.

## The download

[download.yml](../.github/workflows/download.yml) runs after every passed Combined compatibility run and keeps one draft release up to date. A build qualifies when main's own run passed and a client has joined with the same pack:

- After a successful full-pack join, combined.yml uploads `joined-<fingerprint>`: the name and SHA-1 of every JAR the client had. The fingerprint covers the lock files, `overrides/` and `compat/`.
- `tools/download.py` takes the newest passed push run on main whose fingerprint has such an artifact, and compares the list with the `.mrpack` file by file.

The client joins the merge of a pull request with main, not main itself. **So test a pull request on top of the newest main before merging it.** If another pack change is merged in between, main holds a mix that no client has joined, and the download stays at the previous build.

## On-demand join performance (issue #111)

After the workflow change reaches main, run **Combined compatibility** manually with `performance=true` and `quick=false`, optionally specifying a same-repository PR. It uses the reported real-client seed, normal terrain, view distance 8, simulation distance 6 and a 30-minute connected workload (including existing village, airship and UI checks). The job has a 45-minute ceiling, is never a regular PR job, and does not publish the release-qualifying join artifact or change the Full pack status. Compare main and the candidate separately on the same runner class; repeat runs before drawing conclusions.

The repository owner can alternatively post the exact command `/atc benchmark` as a new comment on [issue #111](https://github.com/alexpitcher/AllTheCreate/issues/111). This is an explicit on-demand main-only benchmark (5 GiB server, 6 GiB client), not a regular CI trigger. Other users, PR comments, edited comments, other issues and arbitrary arguments cannot start it or cancel it. The comment is not executed as code; the existing fixed benchmark arguments and sandbox are used. A workflow dispatch remains available for different heap choices or PR comparisons. Both main benchmark entry points share a concurrency group. For the separate integrated-server / single-player test, the owner can post `/atc singleplayer` on the same issue. This runs the existing 8 GiB, 30-minute flying test with its 60-minute ceiling and separate concurrency group; neither command promotes a release. These are distinct tests, not substitutes for one another.

Download `dedicated-join-performance` for structured elapsed stages, GC pause distributions, heap values at collection boundaries, accumulated server lag warnings and sampled console command round-trip latency. Console latency includes polling and queueing; it is **not** MSPT. The client runs software rendering at 10 FPS/4 chunks and shares the CI host with the server; neither GPU performance nor the separate physical host experience is measured. A failed run still attempts to record measurements; a killed runner may not upload an artifact.

The same arguments can be used locally against fresh prepared server/client folders (see `tools/client_box.sh`):

```sh
RESULTS="$PWD/results" tools/client_box.sh run "$PWD/.join" "$PWD" --overrides \
  --seed -7564885385557013715 --view-distance 8 --simulation-distance 6 \
  --client-memory 6G --server-memory 3G --village settlements:base_villager \
  --stay 1800 --perf-output /results/performance.json
```

Start every comparison on fresh worlds with identical settings. These are initial baseline measurements, not yet the full #111 workload: real Apple Silicon, integrated server, true tick percentiles, process RSS, repeated joins and multiple physical clients remain separate work.

## Single-player

`tools/single.py` starts one real client, creates a new world with normal terrain and flies over it in creative mode. The world and the client share one heap here, which no other check covers (issues 90, 121 and 134). `tests/single/explore.js` drives the game through KubeJS. It is copied into the disposable game folder and is never part of the pack.

It reports heap in use after a full collection (at the main menu, just after joining and after exploring), the memory of the whole process, how much memory is allocated each second and by which threads, and the longest time the world stood still. It fails on a crash, on running out of memory, if the player did not move, and on the limits in [limits.json](../tests/single/limits.json): 7 GB of heap in use after exploring, no standstill over 10 seconds after the first 5 minutes, and at most 10% of the time spent collecting memory. The first two are proposed in issue 90, the third is ours.

Run **Combined compatibility** by hand with `singleplayer=true` and `quick=false`, and a pull request number if wanted. That uses every mod, 8192 MB, the seed and distances of issue 90 and 30 minutes of flying. It only runs by hand and never counts as the full-pack check. The `single-player` artifact has the numbers.

- Frames are drawn by the processor. That takes memory a graphics card would hold, so the whole process is larger than on a player's machine, and a runner with 16 GB can run out first. Passing here does not prove that a real computer plays well.
- The world's standstill is measured on the client's clock, so one that also stops the client shows up only when it ends. The run fails if the client says nothing for two minutes.

## Freezes

When a world or the game window does not react for 5 seconds, `atccompat` writes `logs/atccompat-freezes.log` in the game folder: what that thread is doing, twice a second but each stack only once, which other threads are busy, and who allocates memory. A line about memory and allocation follows every 30 seconds, also without a freeze. Every line is on disk at once, so the file is complete up to the moment a game is closed. The file of the game before is kept as `atccompat-freezes-previous.log`. Ask for both when a player reports a freeze. They hold no chat, names or coordinates.

ModernFix 5.29.2 has a watchdog for single-player too. It does not end the game: it logs "A single server tick has taken" after 40 seconds, and then a dump of every thread with its locks. For the locks Java goes through the whole heap, during which everything stands still.

## PR-to-main duplicate testing (issue #171)

For now this is a **shadow report**, not a gate. The Compatibility PR workflow has a small `candidate (<SHA>)` job whose name GitHub sets to the synthetic merge commit. The main-only **PR merge reuse shadow** workflow asks GitHub for the merged PR, newest matching PR workflow run, exact successful job set, and the candidate's Git parents and tree. It reports whether the main push would have been able to reuse the 29 runtime jobs. It trusts GitHub's job/commit metadata, not a PR's uploaded receipt. A changed workflow, test harness, missing candidate/job evidence, different base/tree, direct push, incomplete API response, late, failed or cancelled run all yield no reuse. After partial reruns the exact attempt's job set may be incomplete, which also yields no reuse.

The compatibility job matrix and the full-pack server/client, download and release workflows still run exactly as before. Review shadow reports on real merges (including sequential PRs, squash merges and direct pushes) before enabling reuse. Keep scheduled/manual regression checks. Do not use the shadow result to publish anything. The first merge introducing the workflow cannot qualify because the harness changed and its base had no candidate marker.

To reproduce the report on the main checkout with read-only GitHub CLI authentication:

```sh
python tools/merge_evidence.py --repo alexpitcher/AllTheCreate --before <previous-main-sha> --after <merged-main-sha>
python -m unittest discover -s tests -p test_merge_evidence.py -v
```
