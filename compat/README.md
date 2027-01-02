# atccompat

Our mod for general fixes to the AllTheCreate pack. Use it when a problem needs code. Use [overrides](../overrides/README.md) when a config is enough, and a datapack in [src/main/resources/datapacks](src/main/resources/datapacks) when data is. `FixPacks` loads those above the mods' own data, also in single-player worlds.

## Fixes

| Mixin or class | Problem | Added for |
|---|---|---|
| `AtcCompat` (an alias, not a mixin) | A wrong item id emptied Create's `upright_on_belt` tag for every mod | Create Bionics 2.5.3 |
| `BetterAdvancementsReloadMixin` | Editing the settings while the game ran threw a `ClassCastException`, so they were not applied | Better Advancements 0.4.3.21, issue 100 |
| `BrainMixin` | Reading its own memory from a Settlements villager, which never registered it, crashed the server | Better Than Village 0.1.1 with Settlements 1.0.0-beta.nightly-121326 |
| `ColonySpawnerMixin` with `StartingColony` | It looks for a place 384 to 768 blocks from the player, but only in loaded chunks, and none are that far out. We load one rejected place at a time in the background and let the mod judge it again, until the first colony stands. A good place is held back until the chunks MineColonies claims around it are there too, because it waits for them in one tick | Autonomous Colonies 0.4.4 |
| `ColonyTagMixin` | MineColonies dropped the marks of Autonomous Colonies when it saved a colony, so the mod did not run its own colonies | Autonomous Colonies 0.4.4 with MineColonies 1.1.1448 |
| `ClockwareRandomItemMixin` with `KeptItems` | Every random implant, for loot and for each trade JEI tries out, searched the whole item registry. The implants are now found once | Clockware 1.0.0, issue 151 |
| `ComponentHashMixin` | An item type's default components were hashed again for every stack made of it. The hash is now kept | Recipe Essentials 4.7, issue 151 |
| `QolReachConfigMixin` with `QolConfig` | Item attributes are collected before the server config loads, and reading it then threw 24 errors on each side. Its attributes now wait for the config | Create Quality of Life 1.6.3-fix1, issue 98 |
| `HarmonicsFfmpegLinkMixin` with `DownloadLink` | A dropped connection while looking up the FFmpeg link crashed the game from a menu button. The lookup no longer runs on the drawing thread, is limited to 30 s and three tries, and a failure is written into the mod's instructions file | Create Harmonics 1.1.8, issue 176 |
| `EggJeiMixin` with `AtcMixinPlugin` and `EggWater` | Its JEI pages used a class that Create has removed, so JEI showed neither of its recipes. They now use ours | Create Egg Production 1.1.0 |
| `EntityWaitMixin` with `EntityWait` and `LoadedChunks` | An entity could tick while its own chunk was still being finished, and its first block or fluid read stopped the server. It now waits. Players and their vehicles are not held back | Minecraft 1.21.1 with this many worldgen mods, issue 174 |
| `ForcedChunkManagerMixin` | Every chunk under a new airship was generated in one tick, which froze the server for over 10 seconds. They now load in the background, which the mod already waits for | Create Aeronautics: Discovery 2.4.0 |
| `Freezes` with `FreezeRecorder` (not a fix) | When a world or the game window stands still for 5 seconds, `logs/atccompat-freezes.log` gets what that thread was doing, which other threads were busy, and how much memory each group of threads allocated. It is written while the freeze lasts, so it survives a game that gets closed. ModernFix only reports after 40 seconds, and its dump goes through the whole heap first. When the heap passes 85% while collecting takes a fifth of the time, and again at 95% and half the time, the file also gets the 40 largest classes (`HeapHistogram`), once each per game. Taking that list pauses the game | Every freeze, issue 134 |
| `FrequencyEntryMixin` with `AtcMixinPlugin` | The mod registered its config screen on dedicated servers, which loads a client class and fails. The plugin removes that registration, because linking the lambda fails before any call a mixin could redirect | Create Frequency 0.7.2 |
| `FrequencyNetworkHandlerMixin` | Client-only fields were stripped on dedicated servers, so the mod failed to load | Create Frequency 0.7.2 |
| `assets/create_currency_shops` (files, not a mixin) | Coin piles had no blockstate file, so breaking one threw purple and black bits and the log had 768 warnings. The coins themselves were always drawn correctly | Create: Currency Shops 0.1.1 |
| `GarnishedJeiMixin` with `AtcMixinPlugin` | It registered its JEI categories twice, which JEI refuses with an error. Now it does so once | Create: Garnished 2.1.9.2 |
| `GearsPropagationMixin` with `LoadedChunks` | Every kinetic block looked for the mod's shafts next to it, also in chunks that were still generating, and the server stood still until they were done | Create: Gears n' Kinetics 1.0m |
| `IsotopePlantMixin` with `LoadedChunks` | Random plant radiation samples read the height of unfinished chunks and blocked the entire server; skip only samples that cannot be read immediately | Isotope 0.2.0, issue 146 (candidate pending normal-terrain validation) |
| `JobSiteReadyMixin` with `JobSite` and `LoadedChunks` | Checking a villager's work block read chunks that were still generating and waited for them. The job now waits instead; the job site is kept | Settlements 1.0.0-beta.nightly-121326, issue 177 |
| `NetworkFailureMixin` | A player refused because of a mod on one side only saw "Incompatible client!", and no log named the mod. This logs the channels | NeoForge 21.1.269 |
| `ColonyShopChannel` | The mod registered a required network channel on the client only, so dedicated servers refused every player and could not open its shop. We register it on the server | Autonomous Colonies 0.4.4 |
| `NtglConfigMixin` | Every item with NTGL settings listed the settings folder of every mod again, which kept a server with 400 mods busy for about 35 seconds at each start and `/reload`. The folder is now listed once | NTGL 3.2.0 |
| `OrganEntityMixin` with `AtcMixinPlugin` | Creating the Organ robot read a client-only class and stopped a dedicated server | Create Bionics 2.5.3 |
| `PipeSourceReadyMixin` with `LoadedChunks` | A pipe read a tank or item vault in a chunk still generating. It now tries again later, as it does for an absent chunk | Create 6.0.10 with Gadgets n' Gizmos 2.2.4, issue 174 |
| `PlayerMoveMixin` with `LoadedChunks` | A player who reached terrain that was still being generated made the whole server wait for it inside the player's own movement, for 43 and 88 seconds in one test. Now only that player is held back until the terrain is there | Minecraft 1.21.1 with this many worldgen mods, issue 134 |
| `RatatouilleJeiMixin` | Both mods declared plain recipes to JEI and handed it the holders around them, which JEI 19.76 refuses, so neither showed any processing recipe | Create Ratatouille 1.4.0 and Fried Delights 1.0.5, issue 139 |
| `RcsThrusterMixin` | The thruster read the redstone around it while its chunk unloaded, so one placed thruster kept a server from ever shutting down | Create Propulsion 2.1 |
| `ServerRecipeBookMixin` with `CriterionTriggerAccessor` | Quark unlocks every recipe when a player first joins, and Minecraft searched every recipe advancement again for each of the 34,000 recipes. That froze the server for about 8 seconds. They are now searched once for all of them | Quark 4.1-492 |
| `ShipPhysicsMixin`, `ShipPushMixin` and `ShipTicketsMixin` with `ShipTerrain` | The physics of airships and Loconautics trains made the whole server wait for terrain around a ship. It now asks for the terrain and pauses the ships of that dimension until it is there. A thing that pushes a ship every tick counts once during the pause, or the ship would shoot off afterwards | Sable 2.0.7, issue 134 |
| `SkyVillagePieceMixin` with `StructureTemplateAccessor` and `StructurePaletteAccessor` | For every chunk of a village the game copied all of its blocks before picking those in the chunk: 1.4 million blocks for each of about 70 chunks. It now gets only the blocks of that chunk | Create Sky Village 0.0.38 |
| `VillageHasChunkMixin`, `VillageIsLoadedMixin` and `VillageLandWorkMixin` with `LoadedChunks` | Villages looked for building sites and beacons in chunks that were still generating, with the same standstill. They now skip those, as the mod does with unloaded chunks | Better Than Village 0.1.1 |
| `VillageHasChunkMixin` and `VillageIsLoadedMixin` with `LoadedChunks` | Villages looked for building sites and beacons in chunks that were still generating, with the same standstill. They now skip those, as the mod does with unloaded chunks | Better Than Village 0.1.1 |
| `VillageSpawnQueueMixin` with `SpawnBacklog` and `LoadedChunks` | Looking for a village site read biomes in chunks still generating and waited for them. Those biomes now come from the world generator, once per spot. A site whose chunks are not ready waits 10 seconds, and one site is tried per tick per queue. A village now needs all chunks within its radius ready, so the largest (radius 140) need a server view distance of about 10 | Millénaire 9.0.0-dev-preview.8, issue 149 |
| `ContentFirstReadMixin` with `FirstRead` | The first start in a game folder loaded about 4000 files that had just been written, one by one on the world's thread. They are now opened sixteen at a time first | Millénaire 9.0.0-dev-preview.8, issue 175 |
| `WorldGenRegionMixin` | Optional chunk lookups outside the generating region threw and built a crash report, stalling the server | Rota Roads 2.6.0 |

## Adding a fix

1. Record the evidence: the CI run, stack trace and affected mod versions.
2. Add one mixin or event handler per problem under `src/main/java/uk/alexpitcher/atccompat/`, with a comment saying what breaks without it.
3. List a new mixin in `src/main/resources/atccompat.mixins.json`. `defaultRequire` is 1, so a target that no longer exists stops the game instead of being skipped.
4. Fix behaviour in our code. Do not copy or modify another mod's JAR.
5. Add a row above, and an in-game check in [tests/ingame](../tests/ingame) if a command can show the fix.
6. Add the bug to [MOD_FIXES.md](../research/MOD_FIXES.md), and delete the fix once the mod or Minecraft no longer needs it.

## Build

Gradle 8.10.2 and Java 21, from the repository root:

```sh
gradle -p compat build
```

The NeoForge version comes from `manifest.json`. CI builds the JAR and installs it in every test game. Real servers and players need it too.
