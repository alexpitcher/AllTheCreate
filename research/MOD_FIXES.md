# Bugs in other mods, and how we fix them

We fix these ourselves and send no reports to the authors. Order of preference: a newer version of the mod, then a config in [overrides](../overrides/README.md) or a [datapack](../compat/src/main/resources/datapacks), then code in [atccompat](../compat/README.md). We never change or ship another mod's JAR. "Newest" was checked on 2026-12-31 for Minecraft 1.21.1 with NeoForge.

| Mod | Bug | Our fix | State |
|---|---|---|---|
| Create: Firefighting Additions 0.3.1-release | Server thread sampled in linear probing during nozzle colouring index snapshot (#150, run 53034962949) | `NozzleColoringIndexMixin` uses a detached read-only hash map with identical lookup and null semantics | Candidate; measure index time and exercise dye nozzle |
| Isotope 0.2.0 | PlantEvents.sample calls getHeight on a chunk that has been requested but not generated; freezes captured in CI runs 53021018424 and 53022913955 | `IsotopePlantMixin` with `LoadedChunks` | Candidate; validate on normal terrain with Going Nuclear plants and reactor behaviour intact |
| Rota Roads 2.6.0 (newest) | Biome lookups outside the area being generated stalled the server | `WorldGenRegionMixin` | Fixed |
| Autonomous Colonies 0.4.4 (newest) | Dedicated servers refused every player and could not open the shop, because only the client registers a network channel the mod requires | `ColonyShopChannel` | Fixed |
| Autonomous Colonies 0.4.4 (newest) | No starting colony ever appeared, because it only looks for a place in chunks that are never loaded (issue 109) | `ColonySpawnerMixin` | Fixed. In a normal single-player world with the full pack, a colony stood 2m22s after joining. Founding it froze the game for 50 s until its chunks were loaded first |
| Autonomous Colonies 0.4.4 (newest) | It did not recognise its own colonies, because MineColonies drops its marks (issue 109) | `ColonyTagMixin` | Fixed |
| Create Aeronautics: Discovery 2.4.0 | Each new airship froze the server for over 10 seconds while its chunks generated | `ForcedChunkManagerMixin` | Fixed. Longest pause in the client join: 0.6 seconds |
| Create Frequency 0.7.2 (newest) | Did not load on a dedicated server | `FrequencyEntryMixin`, `FrequencyNetworkHandlerMixin` | Fixed |
| Better Than Village 0.1.1 | Crashed the server when it met a Settlements villager | `BrainMixin` | Fixed |
| Clockware 1.0.0 | Each random implant searched every registered item, including during JEI's villager trade setup (issue 151) | `ClockwareRandomItemMixin` | Candidate. The effect on JEI start is not measured |
| Clockware 1.0.0 | Every living entity built a new implant stack, with a secure random UUID, for each slot check on every tick. About 32 s of an 851 s server-thread profile of a beta.114 single-player run | `ClockwareSlotCompareMixin` | Candidate. Not profiled again with a player |
| Pollution of the Realms with TFMG 1.3.3a | Its patches miss TFMG's current coke oven and blast furnace, so neither made any pollution | `TfmgCokeOvenPollutionMixin`, `TfmgBlastFurnacePollutionMixin` | On a server, one used coal or fuel unit released one carbon block; without the fix, none |
| Create Railways Navigator 0.10 | Registered its key after the client had started, so NeoForge read saved bindings without it | `NavigatorLateKeyMixin` with `NavigatorKeys` | Candidate until a client log is checked |
| Millénaire 9.0.0-dev-preview.8 | On a first start, resolved the real path of two folders before each of 3834 file writes on the server thread: 18 s on Windows | `MillenaireDeployPathsMixin` asks once per folder per deployment | Deployment 3.4 s, same files; the whole first-start stall fell from 25 s to 11 s |
| Recipe Essentials 4.7 | Hashes an item's default components in every stack's constructor, seen in JEI startup samples (issue 151) | `ComponentHashMixin` | Candidate. The time saved is not measured |
| Create Quality of Life 1.6.3-fix1 | Read its server config before it was loaded while item attributes were collected (issue 98) | `QolReachConfigMixin` | Candidate. Reach in game is not tested |
| Create Harmonics 1.1.8 | A dropped connection during the FFmpeg link lookup crashed the game from the library screen (issue 176) | `HarmonicsFfmpegLinkMixin` | Candidate. The button has not been pressed in game |
| Settlements 1.0.0-beta.nightly-121326 | Checking a work block waited for unfinished terrain: 10.7 s of 254.7 s in an owner's profile (issue 177) | `JobSiteReadyMixin` | Candidate. Villagers working after the terrain arrives is not tested |
| Better Than Village 0.1.1 (newest) | The server stood still in a new world while a village looked for a building site in chunks that were still generating (issue 103) | `VillageHasChunkMixin`, `VillageIsLoadedMixin` | Fixed for the village's catch-up work. Its other jobs have the same check, not seen to freeze |
| Better Than Village 0.1.1, Create 6.0.10, Minecraft | Lamp posts, a pipe next to an item vault and a villager's fluid check waited for unfinished chunks (issue 174) | `VillageLandWorkMixin`, `PipeSourceReadyMixin`, `EntityWaitMixin` | Candidate. Lamp building, vault pumping and swimming are not tested in game |
| Millénaire 9.0.0-dev-preview.8 | Looking for a village site waited for terrain that was still generating: 24.6 s of 254.7 s in an owner's profile (issue 177) | `VillageSpawnQueueMixin` | Candidate. Normal-terrain timing and an actual founding are not tested |
| Millénaire 9.0.0-dev-preview.8 | First start waited about 23 s loading freshly written content files (issue 175) | `ContentFirstReadMixin` | Candidate. The gain is measured for the file reads alone on one Windows machine, not in game |
| Create: Gears n' Kinetics 1.0m (newest) | The server stood still while a kinetic block looked for gears in a chunk that was still generating (issue 104) | `GearsPropagationMixin` | Fixed, from the stack dump and the code. The freeze could not be repeated, with or without the fix |
| Create: Garnished 2.1.9.2 | Its JEI plugin failed, because it registers every category twice (issue 108) | `GarnishedJeiMixin` | Fixed |
| Create Egg Production 1.1.0 (newest) | JEI showed neither of its recipes, because its pages use a class that Create has removed (issue 108) | `EggJeiMixin` | Fixed |
| Create: Currency Shops 0.1.1 (newest) | Coin piles have no blockstate file: 768 warnings, and purple and black bits when one breaks (issue 93) | Blockstate and particle models in atccompat's assets | Fixed |
| Create: Extra Casing 4.0.4 (newest) | Green copper casing could not be washed | `recipe_fixes` datapack | Fixed |
| Create: Bionics 2.1.1 | Diorite did not mill, ten other recipes and the Anole's drops failed to load, and the Seeker and Matchbox could not be created at all | Updated to 2.5.3, which fixes all of these | Fixed |
| Create: Bionics 2.5.3 (newest) | Creating its unfinished Organ robot stops a dedicated server. Its parts have no recipe, so this takes creative mode, a command or another mod | `OrganEntityMixin` | Fixed |
| Create: Bionics 2.5.3 (newest) | A wrong item id emptied Create's `upright_on_belt` tag, so bottles and other upright items would lie flat on belts | An alias for the id, in `AtcCompat` | Fixed |
| Create Springs 1.2.1 (newest) | Portative steam engine and punchcard could not be assembled | `recipe_fixes` datapack | Fixed. Loading is tested, assembling one is not |
| Stoneholm 2.0 | Cleric loot table fails to load. No structure uses it, so players notice nothing | `recipe_fixes` datapack | Fixed. 3.1.3 still has the bug |
| Tracks 1.0.1 (newest) | The track mount dropped nothing and no tool was right for it | `tracks_fixes` datapack | Fixed. Three errors about the mod's own tag files stay in the log, because a datapack can add to a tag but not remove a bad file |
| Lithium 0.15.4 (newest) with Create Confectionery 1.1.3b | One bucket of black or ruby chocolate on open ground crashed the server, again at every start. Lithium counts the blocks a fluid searches in one byte, which overflows for fluids that look 7 or more blocks ahead | `mixin.block.fluid.flow=false` in `overrides/config/lithium.properties` | Fixed. Fluids flow by Minecraft's own, slower code |
| Create Propulsion 2.1 (newest) | One placed RCS thruster kept a server from ever shutting down | `RcsThrusterMixin` | Fixed |
| NTGL 3.2.0 | Listed the same folder in every mod once per item, which added about 35 seconds to every server start with 400 mods | `NtglConfigMixin` | Fixed |
| NTGL 3.2.0 | The client could crash while loading (`ConcurrentModificationException` in `ClientTickHandler`), seen in one full-pack join: a gun's renderer added itself to a list while a tick was going through it | `NtglClientTickMixin` | Fixed. The crash is random, so no test repeats it |
| Quark 4.1-492 with 34,000 recipes | The server froze for about 8 seconds when a player first joined, because each unlocked recipe searched every recipe advancement again | `ServerRecipeBookMixin` in atccompat | Awaiting first-join timing and saved-data comparison |
| Create: Ender Link 1.4.1 | The client could crash at startup (`Trying to access unbound value: createenderlink:scope_filter`), seen in one full-pack join | `EnderLinkClientTickMixin` | Fixed |
| Create: Improve 1.4.5 with Create Mobile Packages 0.7.7 | The client crashed at startup (`createimp$tokenIsNotRealFluid` injection failure): Improve is built for Mobile Packages 0.7.8 | Mobile Packages 0.7.8 | Fixed |
| 23 mods, mostly Big Cannons Advanced Technologies, Solarpunk, The Air Wars, Loconautics and Crafts & Additions | About 300 blocks belong to no tool, so mining them gives nothing | `block_fixes` datapack | Fixed |
| 18 mods, mostly Big Cannons Advanced Technologies, Create: Framed, The Air Wars and Garnished | About 330 blocks have no loot table, or one in a folder that Minecraft 1.21 ignores | `block_fixes` datapack | Fixed. A fluid shell drops without its fluid, as Create Big Cannons' own does |
| Steel Armor Blocks 1.4.3 | 505 recipes sat in an ignored folder, so only 66 of its 388 items could be crafted. Three armour blocks had empty loot tables | `block_fixes` datapack | 320 can be crafted now. The other recipes are for slabs, stairs and letters the mod no longer has, and the remaining 68 items never had a recipe |
| Steam 'n' Rails with Quark | Tracks in Quark wood dropped nothing, because our own `railways-absent-woods` still hid their loot tables | Conditional tables in that datapack | Fixed. When you add a mod with its own wood, check that datapack |
| Old Infrastructure 1.2.1 | Eight recipes sat in an ignored folder: the big levers, signs and electric support could not be crafted. Nothing made its silver sheet, which other recipes need | `block_fixes` datapack | Fixed. The silver sheet recipe, from any zinc sheet, is ours |
| Horse Power, Interiors | The horse crank, kelp chairs, kelp seat, seatwood planks and wall-mounted table had their recipes in an ignored folder | `block_fixes` datapack | Fixed |
| More Conveyor, Hypertube, Extra Casing, Transmission, The Air Wars, Things & Misc and others | Tags in an ignored folder: cables and chains did not count as conveyor connectors, titanium tools could not be enchanted, casings were missing from Create's casing tag | `block_fixes` datapack | Fixed |
| Just Enough Breeding 3.3.1 (newest) | JEI's breeding, taming and trust pages were empty: it calls a method that our JEI 19.44.0 does not have | Version 3.2.1, which fits our JEI | Fixed. Go back to the newest when JEI is updated |
| Storage Drawers, Simulated Additions, Graphs & Power | Three key buttons had no loot table. The mid-drive engine and the FE battery controller belonged to no tool. All five gave nothing when mined | `block_fixes` datapack | Fixed |
| Towns and Towers 1.13.11 | Nile villages never got their mason, leatherworker or large house, because the list of houses misspells three file names | `worldgen_fixes` datapack | Fixed |
| Towns and Towers 1.13.11 | Beach villages never got their lighthouse keeper, sparse jungle villages their chief, mediterranean villages their bishop, and a meadow shepherd's house its villager, because the lists that name them are missing | `worldgen_fixes` datapack | Fixed. The mod's own files for the first three hold no villager and the meadow village has none, so all four get Minecraft's plains villagers, without a job at first |
| Stoneholm 2.0, Integrated Villages 1.4.0, Structory 1.3.17, Let The Adventure Begin 4.1.1 | Some rooms never got their villager, golem or drowned, and a market stall and a well lacked their lower part, because of misspelled names | `worldgen_fixes` datapack | Fixed. Stoneholm's damaged fountain file (`poi/v4/founten.nbt`) is not: that room is never built, and the log shows one error |

"Newest" for the CurseForge mods comes from a web search, since our cloud sessions cannot open CurseForge. Better Than Village's newest version is not known.

When you update one of these mods, try the pack without the fix. If the bug is gone, delete the fix and its row. What the remaining lines in the logs mean is in [DATA_ERRORS.md](DATA_ERRORS.md).

## Faults that no log shows

Minecraft 1.21 renamed the data folders (`loot_tables` to `loot_table`, `recipes` to `recipe`, `tags/blocks` to `tags/block` and so on) and skips the old ones without a word. A mod that kept them starts cleanly but its blocks drop nothing. `tools/check_mod.py` prints `UNREAD` for such files.

On 2026-12-31 we mined all 16,521 modded blocks of the 258 Modrinth mods on a local server with a simulated player ([tools/mine_all.js](../tools/mine_all.js): netherite pickaxe with and without silk touch, shovel, axe, shears). 1,702 gave nothing before `block_fixes`, 1,270 after. The rest is meant to: fluids, technical halves, cakes, vents and ore nodes, blocks whose drops depend on their state, and owner-protected or creative blocks. The 51 server mods that came in with PRs 51 and 60 then had the same test: 18,146 blocks, of which 1,316 give nothing. The CurseForge mods were not in either test.

A world with one of each of those blocks also ran, stopped and started again without errors.

On the same day we tested normal terrain with 358 server mods from Modrinth, without the 37 mods that our cloud session cannot download:

- 2,304 new chunks in 16 places across the Overworld, the Nether and the End: no crash, no stuck chunk, and a clean restart.
- A real client (with software drawing) created a new single-player world, visited all three dimensions, left the world and opened it again. Our datapacks were active there.
- Structures name parts by file or pool, and Minecraft skips a wrong name with at most a warning. Comparing all names found the misspellings that `worldgen_fixes` corrects. Others remain where the part does not exist at all, for example cave rooms in Let The Adventure Begin.

Not fixed, because the effect is small: about 50 advancements in ignored folders (Create Metallurgy, Create Structures Arise and others), and fluids that such mods list as water.
