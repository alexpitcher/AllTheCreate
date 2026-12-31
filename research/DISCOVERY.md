# Finding new mods

[`candidates.csv`](candidates.csv) lists candidates and their status. It is generated: record decisions in [`dispositions.json`](dispositions.json), then run `python tools/discover.py`. The issue reviews in [`dispositions.csv`](dispositions.csv) are read too, matched by slug; an entry in the JSON file or a pin wins over them.

| Status | Meaning |
|---|---|
| `pinned` | the pack installs it, at the version shown |
| `alias` | has the same name as a project on the other service; confirm it is the same mod |
| `held` | wanted or considered, but blocked; the note says by what |
| `test-failed` | tried and failed; the note names the run or reason |
| `blocked-download` | the author does not allow automated downloads |
| `unsuitable` | left out on purpose |
| `unreviewed` | nobody has looked yet |

A disposition is keyed by `mr:<Modrinth project ID>` or `cf:<CurseForge project ID>`:

```json
{"cf:123": {"status": "test-failed", "version": "456", "note": "crashes on boot, run 789"}}
```

Give `version` (Modrinth version ID or CurseForge file ID) for failures: discovery then prints `RETEST` when a newer file appears.

## Refresh from both services

Run [Discover mods](https://github.com/alexpitcher/AllTheCreate/actions/workflows/discover.yml) on `main`. The job summary lists new and retestable candidates, and the `candidates` artifact holds the full catalogue. Each run starts from the last successful run's catalogue, so "new" means new since then; the committed `candidates.csv` is only the fallback. It changes no pins. Modrinth alone needs no key: `python tools/discover.py --modrinth`.

Neither service offers a "what depends on Create" query, so this is text and category search, filtered to projects that require Create, Sable or Aeronautics or name them. An add-on with an unrelated name whose latest version does not declare the dependency can be missed. Same-name matching across services can be wrong in both directions.

## Check a candidate

```sh
python tools/check_mod.py https://cdn.modrinth.com/data/<project>/versions/<version>/<file>.jar
```

It reads the JAR's metadata and compares mod IDs, required dependencies and conflicts with the Modrinth pins. It does not read CurseForge or GitHub pins, and a clean result is not a boot test. `UNREAD` means the mod keeps data in folders that Minecraft 1.21 ignores; see [MOD_FIXES.md](MOD_FIXES.md#faults-that-no-log-shows) before adding it.

## Pin a CurseForge file

An `extras.json` entry needs the exact filename and SHA-1, which only the CurseForge API gives, and only `main` holds its key. List `{"slug", "project", "file"}` in [`lookup.json`](lookup.json). The next run of Discover mods prints a `LOOKUP` line for each, and one for each library it requires. It runs on its own only when `tools/discover.py` or its workflow changes on `main`; otherwise start it by hand. Check `game`, `neoforge` and `distributable` before pinning.
