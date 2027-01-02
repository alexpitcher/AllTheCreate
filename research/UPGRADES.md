# Upgrading a world, and going back

A new pack version must not damage the world people already have. `tools/upgrade.py` rehearses that on a
world it generates itself. **Never give it a real world or a player's save.**

## What one run does

1. The old server generates a world and builds content in it: a village, a track line, a powered millstone,
   fluids, a moving rope pulley, a villager, a colony, and chests and placed blocks sampled from every mod that has them.
2. The stopped server's `world/`, `config/` and `defaultconfigs/` are backed up, with a SHA-256.
3. A copy starts on the candidate server, saves, and starts again.
4. The files of the upgraded world are compared with the old ones: chunks, block counts per chunk section,
   block entities, entities, stored item and fluid stacks, and mod save files. Any loss fails the run, and so
   does a block, item, fluid, entity type, biome or other registry id that the candidate no longer has.
5. The backup is restored, started on the old server again and compared the same way.

The report has the result, what was lost, load messages the old server did not show, timings and disk space.

## Run it

**In GitHub Actions:** run *Upgrade and rollback* by hand on `main`. `old` is the commit of the version
players have now. Leave `pr` empty to upgrade to `main`, or give a pull request number. It uses the whole
pack, including the CurseForge mods, and then joins the upgraded world with a game client.
Download the `upgrade-report` artifact. The upgraded-world client join gives the server 3 GB of heap and the client 6 GB, which is what the CI machine can hold.

Run it before merging or releasing a change to the NeoForge or Minecraft version, a compatibility change,
the removal or downgrade of a mod, or a risky addition.

**Locally:** install two servers (`tools/smoke.py --install-only`), put each version's mods and `atccompat`
in their `mods/` folders, read the Minecraft EULA, then:

```sh
python tools/upgrade.py --old old-server --new new-server --work upgrade-run --accept-eula
```

It needs Java 21, 8 GB of free memory for the server and about 1 GB of disk for each side's mods.
Use `--old-overrides` and `--new-overrides` when the versions have different `overrides/` folders.

## What it does not show

- **A grown colony.** The fixture founds one and checks it is still there; it has no developed buildings or workers to compare.
- **Trains, stations, rail signals and player-built contraptions.** The fixture has plain track and one pulley.
- **Players:** their inventories, positions and advancements.
- **Changes in value.** A block, item or entity that survives with different settings or contents counts as
  kept, apart from the stacks it stores.
- **The Nether, the End and modded dimensions** beyond what their save files hold.
- A few of each mod's blocks and items are sampled, not all of them. A mod that only changes recipes or
  world generation is not covered, and new chunks next to old ones are not inspected.

## Updating a real server

1. Stop the server. Copy `world/`, `config/`, `defaultconfigs/`, and the old server's `mods/` (or note the
   exact pack release) somewhere that the server never writes to. Check the copy opens, and keep it.
2. Make sure there is free disk space for at least that copy and one more.
3. Install the new pack, start, check the log for `Unknown registry key`, and join before letting others in.

## Rolling back

1. Stop the server.
2. Move the upgraded `world/`, `config/` and `defaultconfigs/` aside. Do not delete them yet.
3. Restore all three from the backup, and put the old pack's `mods/` back.
4. Start and join. Everything built after the upgrade is gone; say so to the players.

**Never start the upgraded world with the older mods.** Minecraft removes what it does not recognise and saves
the result, so the damage is permanent.
