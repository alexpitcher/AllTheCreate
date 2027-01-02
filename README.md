# AllTheCreate

A separate survival server for friends: start in a village, explore an existing railway network, discover working machinery, and build whatever takes our fancy. Train 3.0 is unaffected. [The plan](https://alexpitcher.co.uk/create/).

## Download

**[Get the latest tested pack](https://github.com/alexpitcher/AllTheCreate/releases)**: the entry at the top, "Download AllTheCreate …", with its version and mod count.

Until the first release is published it is a draft, so sign in to GitHub with an account that can edit this repository. The draft always holds main's newest build that passed the server checks and that an automated client joined with every mod in it. If the page is empty, no build has passed both yet.

### Play

1. Download `AllTheCreate-<version>.mrpack`.
2. Update Prism Launcher to 11.0.3 or later. CurseForge downloads have needed an API key since July 2026, and [older versions do not send one](https://github.com/PrismLauncher/PrismLauncher/releases).
3. In Prism: **Add Instance → Import**, choose the file. Prism fetches the mods, NeoForge and Minecraft.
4. Prism 11.1 and later list the mods that do not come from Modrinth and ask whether you trust them. Tick the box to continue. Expect the CurseForge files, a few from GitHub, and our own `atccompat`.
5. In the instance settings, give it 4 to 6 GB of memory and Java 21. In one test each on Windows, both joined a dedicated server and flew for 10 minutes or more. At 4 GB, 3.3 to 3.8 GB was in use, so there is little to spare; use 6 GB if the computer has it. The whole game took up to 9.4 GB of the computer's memory at 4 GB and 10.8 GB at 6 GB. Long sessions, higher render distances, shaders and macOS are untested.

On a Mac with Apple silicon, Create Harmonics cannot download FFmpeg, which it needs to play your own audio in its jukeboxes. Other sounds do not need it. To add it, run `brew install ffmpeg`, then link both programs into the instance and restart:

```sh
mkdir -p "<Prism instance>/minecraft/audio_providers/ffmpeg"
ln -s "$(brew --prefix)/bin/ffmpeg" "$(brew --prefix)/bin/ffprobe" "<Prism instance>/minecraft/audio_providers/ffmpeg/"
```

We have not tried this on a Mac yet.

Prism 12.0.0 imported all of the pack's Modrinth files correctly. Its CurseForge downloads have not been tried yet, and no person has played this build.

### Host a server

1. Import the client pack into Prism as above.
2. Download `AllTheCreate-server-<version>.zip` from the same place and extract it into an empty folder. It holds `atccompat`, our configs, and a list of the other mods.
3. With Python 3 and Java 21 installed, run this in that folder. It downloads the mods, checks every file and installs NeoForge:

   ```sh
   python3 install.py
   ```

4. Read the [Minecraft EULA](https://www.minecraft.net/eula), and if you agree, create `eula.txt` with the line `eula=true`. Then start `run.sh` or `run.bat`. The script also writes a `server.properties` if there is none: Minecraft's own default ends the server when one tick takes 60 seconds, and kicks players who fly in airships. In an older server folder, set `max-tick-time=300000` and `allow-flight=true` yourself. The raised limit is temporary, until the pack [runs without such long ticks](https://github.com/alexpitcher/AllTheCreate/issues/146). The installer defaults to 8 GB of heap for portability. For the 469-mod pack on a dedicated host with 16–20 GB **available to the JVM plus OS/native overhead**, start at `-Xmx16G` (for example `-Xms4G`) in `user_jvm_args.txt`; leave enough physical headroom for the OS, JVM native buffers and any other services. If 16–20 GB is the total machine/VM RAM rather than the heap budget, start lower (e.g. 12–14 GB on a 16 GB machine). Increase to 20 GB only if GC logs show sustained heap pressure and physical RAM permits it. More heap cannot solve blocking chunk generation. Keep Java 21's default G1 collector initially and use `-Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M` to compare pauses and allocations. This sizing is a starting recommendation, not a tested minimum. Our automated test runs it with 4 GB: with one player on a flat world it peaked at 2.2 GB and still used 1.4 GB after a full collection. Real terrain, builds and more players need more, and less than 4 GB is untested.

To copy files a client already has instead of downloading them again, add `--mods-from "<Prism instance>/minecraft/mods"`.

#### Generate the world before people play

A server that has to make new terrain while someone explores spends its time on that. Generating it beforehand with Chunky, which is in the pack, moves the work to a time when nobody is waiting. On a test server (i9-9900KF, 8 GB heap) a 160 by 160 block patch loaded in under a second from pre-generated terrain, against 9 to 13 seconds when it had to be made.

Do this once on a new world, with nobody online. In the server console:

```
chunky spawn
chunky shape square
chunky radius 5000
chunky start
```

`chunky pause` and `chunky continue` stop and resume it, including after a restart. `chunky progress` shows the rate and time left.

A 1,000 block pilot ran at 27 chunks a second and added 275 MB. Scaled up, radius 5000 is about 390,000 chunks, 4 hours and 7 GB on that machine. Slower processor cores take longer. This covers the Overworld only.

Things to know:

- SimpleBackups is on by default: a full copy of the world every two hours, up to 10 copies and 25 GB, in `simplebackups/`. With a pre-generated world, check the disk has room, or change `config/simplebackups-common.toml`.
- Players can still walk past the generated area. If you want them stopped at its edge, use `worldborder center` with the spawn position that `chunky spawn` printed, then `worldborder set 10000`.
- Rota Roads plans more roads as structures are generated. Let `rotaroads status` show nothing pending before people join.

### Publish a release

In Actions, run [Release](https://github.com/alexpitcher/AllTheCreate/actions/workflows/release.yml) on main. The draft's last line gives the two inputs. It publishes the same files as a pre-release that everyone can see, and does not rebuild the client pack.

## Status

The [combined inventory](research/INVENTORY.md) maps the website to the cross-provider experiment. See [CI and local reproduction](research/CI.md), [source manifests](research/upstream.csv) and [combined runs](https://github.com/alexpitcher/AllTheCreate/actions/workflows/combined.yml). The smaller profiles are controls. The combined server tries MineColonies 1.1.1448 alongside Caretaker with no active colonies. See trials.json for explicit dependency substitutions keyed by requesting version and requested version, with the selected version as value.

This is a test harness, not a production-ready full modpack. The catalogue holds candidates, not compatibility claims. The initial profiles deliberately isolate failures:

| Profile | Contents |
|---|---|
| core | Create |
| rail | Core + Railways Untold + Infinite Railways |
| exploration | Rail + Aeronautics and Discovery, generated Create structures, caravans, sea trade, and their dependencies |
| frequency | Core + Create Aeronautics + Create Frequency, which needs our compat mod on a dedicated server |
| network | Rail + Steam 'n' Rails, Pantographs & Wires, Xaero's World Map and Track Map, which Infinite Railways or its generated network can use, plus Jade, ModernFix and FerriteCore |
| logistics | Core + Create logistics add-ons: remote terminal, stock ticker, filters, package couriers, Applied Kinetics (with AE2) and Tweaked Controllers |
| utilities | Core + minimap, inventory and HUD helpers, and performance mods |
| decor | Core + Create food, casing, glass and trim add-ons |
| moderntech | Core + Create Aeronautics + Modern Tech, whose 1.1.0 release crashed dedicated servers |
| automation | Core + KubeJS with its Create bridge, and schematic, blueprint and quality-of-life add-ons |
| packages | Core + Create storage and package logistics add-ons |
| food | Core + Create food and drink add-ons |
| materials | Core + Create building materials, stone generation and small utility add-ons |
| extras | Core + Create fixes and tool add-ons |
| treats | Core + more Create food and decoration add-ons |
| colonies | Rail + MineColonies, five pinned CurseForge dependencies including TownTalk and our server-only Colony Caretaker (inactive by default); CI on relevant main changes or manual dispatch with CurseForge API access |

Minecraft 1.21.1, NeoForge 21.1.269 and Java 21 are the first *test targets*, not a final platform decision. The root versions in `manifest.json` and resolved file hashes in `lock.json` are checked into Git. `curseforge.json` pins project/file IDs; the API provides hashes and dependencies at install time. No JARs are committed or redistributed.

## Reproduce the tests

With Python 3.12+ and Java 21:

```sh
python -m unittest discover -s tests -v
python tools/pack.py validate
python tools/pack.py install --profile rail --output .test-server/mods
# Read https://www.minecraft.net/eula and accept for the disposable test server.
python tools/smoke.py --work .test-server --accept-eula
python tools/pack.py export --profile rail --output dist/AllTheCreate-rail.mrpack
```

Always use a fresh test directory. The smoke script refuses an existing world, binds the server to localhost, tests initial boot, a forced chunk region, save and clean restart. It does **not** yet prove actual rail topology, NPC behaviour, multiplayer login, client rendering, recipes or machine functionality.

CI runs metadata/unit tests and isolated server smoke jobs for each locked Modrinth profile. Logs are uploaded even for failures; a client pack is only uploaded after that profile passes. A successful boot is not a claim of complete compatibility. Hosted, disposable runners are used instead of executing untrusted mod JARs on a home infrastructure runner.

## CurseForge

CurseForge-only files must not disappear from our pack. Obtain a developer API key at [CurseForge for developers](https://console.curseforge.com/) and save it as `CURSEFORGE_API_KEY` in the repository's `curseforge` environment, limited to the `main` branch. Never commit the value. [Official API documentation](https://docs.curseforge.com/rest-api/) and [download authentication](https://blog.curseforge.com/introducing-api-key-authentication-for-curseforge-file-downloads/).

Then run **CurseForge colony integration** from Actions on main. It validates the exact file IDs, game/loader, required dependencies, published SHA-1 and file size, downloads into the same disposable server's mods directory, verifies Colony Caretaker's release SHA-256, and runs the exact same smoke tests. The key is scoped to the download step. The server does not receive it.

Local alternative:

```sh
python tools/pack.py install --profile rail --output .test-colonies/mods
# Export CURSEFORGE_API_KEY securely in your shell first.
python tools/curseforge.py --output .test-colonies/mods --manual-dir manual-mods
python tools/smoke.py --work .test-colonies --accept-eula
```

If a project does not permit third-party distribution, obtain the JAR through the official CurseForge client/site and place it in the local manual directory, provided the API exposes the file's metadata for verification. Do not invent CDN links or redistribute restricted JARs. If metadata is unavailable, document the blocker and obtain an authorized checksum before adding a manual-file lock.

Colony Caretaker requires no client install; version 1.1.1 is pinned, and MineColonies 1.1.1396 is its upstream-tested target. Nothing is kept active at launch; no extra player permissions or stock hook. CI checks those defaults. The candidate library versions still need the full runtime test.

## Adding mods

1. Add or update a candidate in `catalogue.json` with a project source.
2. Identify its exact compatible release and loader; add roots to a test profile or CurseForge project/file IDs to the appropriate profile.
3. Run `python tools/pack.py resolve` deliberately to refresh Modrinth lock metadata. Review all changes, including transitive dependencies.
4. Run tests and open a PR. Use logs to diagnose actual failures; do not remove projects silently or mark a boot test as functional proof.
5. Add recipe fixes, pinned configs and behavioural tests before promoting the profile to production.

Next milestones: expand both catalogues from upstream listings and existing large packs; full client join and registry comparison; generated integration tests for rails, roads, village layouts; machine and recipe tests; TPS/MSPT baselines; world upgrade/backup rehearsals; combined client and server distribution.

Railways Untold 1.2.4.2 broke Infinite Railways 0.3.1 at startup because SchematicPlacer.clearAreaAboveStation was missing. Keep 1.2.2 pinned until a newer pair passes the server tests.
