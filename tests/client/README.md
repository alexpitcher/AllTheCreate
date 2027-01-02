# Client checks

Scripts for checking behaviour in the full pack's real client. CI does not run them.

A small test mod (`probe/`) opens a flat creative world called `atc-verify` and runs whatever check it is handed,
so one game start serves many checks.

1. Make a separate client instance of the pack. Add `-Datcprobe.enabled=true -Datcprobe.dir=<work folder>` to its
   Java arguments.
2. Set `ATC_WORK` to the same work folder.
3. Build the test mod into the instance:
   `python tests/client/run.py probe --game <minecraft folder> --libraries <launcher libraries>`
4. Start the instance, then run checks: `python tests/client/run.py check Data135 Rigs`

Logs go to `<work folder>/out/`, screenshots to `out/screenshots/`. Checks place blocks and edit settings in the
test instance, so never point this at a world or instance you want to keep.

| Check | What it looks at | Issue |
|---|---|---|
| `Jei108` | Egg Production and Garnished categories and lookups | 108 |
| `Jei139`, `Ratatouille` | Potion fluids, creative tabs; Ratatouille pages | 139 |
| `Data135`, `Outputs` | Repaired recipes and tags; recipes that give nothing | 135 |
| `Machines`, `Rigs`, `Craft` | Repaired recipes run in real machines | 135 |
| `Others` | Create QOL reach, Train Utilities advancements, villager professions | 98, 102, 140 |
| `Jobs` | Villagers taking modded jobs | 140 |
| `Settings`, `Flight` | Live settings changes, jetpack | 98, 100 |
| `Ship`, `Airship`, `Persist`, `Absent` | Sable physics data; run `Persist` after a restart | 136 |
| `Sounds` | Repaired sounds decode; it cannot tell how they sound | 97 |
| `Harmonics` | Library buttons with the network cut off | 176 |
| `AddedContent` | Recipes and blocks of the namespaces in `<work folder>/added-namespaces.txt` (`namespace issue` a line) | 39, 40, 41 |
| `NtglTickers`, `NtglRender` | NTGL's tick maps take entries while read; every NTGL item renders in the hand | 125 |
| `Models`, `Looks` | Items and blocks drawn as missing, and a screenshot of connected textures; compare runs with a setting on and off | |
| `Soak` | Half-hour flight over normal terrain: tick percentiles, memory, stall stacks, flight recording | 90, 150, 177 |

`Soak` needs a default-terrain world: create an empty file `<work folder>/normal-world` before starting the instance,
and the test mod opens `atc-normal` (survival difficulty, fixed seed 20270102) instead. Delete the world first for a
cold run, and give the check a long timeout (`--timeout 2900`). An empty `<work folder>/soak-short` cuts it to seven
minutes.
