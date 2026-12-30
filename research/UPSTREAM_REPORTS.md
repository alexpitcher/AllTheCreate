# Bugs to report to mod authors

Each entry is ready to paste. Nothing here has been sent. Before sending, check that the bug is still in the mod's latest release. All were seen on Minecraft 1.21.1 with NeoForge 21.1.269 and Create 6.0.10. When a mod releases a fix, update its pin and delete our workaround.

| Mod | Version | Where | Our workaround |
|---|---|---|---|
| Rota Roads | 2.6.0 | [CurseForge](https://www.curseforge.com/projects/1760507) | `WorldGenRegionMixin` |
| Create Frequency | 0.7.2 | [Issues](https://github.com/ripiters/Create-Frequency/issues) | `FrequencyEntryMixin`, `FrequencyNetworkHandlerMixin` |
| Better Than Village | 0.1.1 | [CurseForge](https://www.curseforge.com/projects/1772495) | `BrainMixin` |
| Create: Extra Casing | 4.0.4 | [Issues](https://github.com/Reggarfgod/create_extra_casing/issues) | `recipe_fixes` |
| Underground Village, Stoneholm | 2.0 | [Issues](https://github.com/Reggarfgod/Underground-Village/issues) | `recipe_fixes` |
| Create: Bionics | 2.1.1 | [Modrinth](https://modrinth.com/mod/create-bionics) | `recipe_fixes`, milling only |
| Create Springs | 1.2.1 | [CurseForge](https://www.curseforge.com/projects/1403841) | `recipe_fixes` |
| Tracks | 1.0.1 | [CurseForge](https://www.curseforge.com/projects/1519765) | None |

## Rota Roads: biome lookups outside the region being generated stall the server

> Rota Roads 2.6.0 looks up biomes in chunks outside the `WorldGenRegion` being generated. The lookup passes `requireChunk = false`, but `WorldGenRegion.getChunk` still throws for chunks out of range, and Minecraft builds a full crash report for each throw. With many lookups the server stalls until the watchdog stops it. Reading the biome from the chunk generator's biome source avoids the chunk lookup.

Evidence: runs [52839716485](https://github.com/alexpitcher/AllTheCreate/actions/runs/52839716485) and [52842181363](https://github.com/alexpitcher/AllTheCreate/actions/runs/52842181363).

## Create Frequency: fails to load on a dedicated server

> Create Frequency 0.7.2 does not load on a dedicated server, for two reasons:
>
> 1. `CreateFrequency` registers its config screen on both sides, which loads a client-only class.
> 2. `FrequencyNetworkHandler` marks `CLIENT_NAMES_CACHE` and `lastSyncRequest` as client-only, so they are stripped on a server, but the static initialiser still assigns them. This throws `NoSuchFieldError`.
>
> Registering the screen only on the client, and moving the two fields to a client-only class, fixes both.

## Better Than Village: crashes with villagers from other mods

> Better Than Village 0.1.1 crashes the server when it ticks a villager whose brain lacks your memory types. `VillagerController.tick` calls `Brain.getMemory`, which throws `IllegalStateException` for an unregistered memory. Settlements 1.0.0-beta.nightly-121326 triggers it: its `BaseVillager` extends `Villager` but builds its brain from its own memory list. Checking `brain.checkMemory(type, MemoryStatus.REGISTERED)` first, or skipping such villagers, avoids the crash.

Evidence: [run 52846138060](https://github.com/alexpitcher/AllTheCreate/actions/runs/52846138060).

## Create: Extra Casing: green copper casing cannot be washed

> In 4.0.4, `data/create_extra_casing/recipe/washing/green_copper_casing.json` fails to load on 1.21.1. Its result uses `"item"`, which is now `"id"`.

## Underground Village, Stoneholm: cleric loot table fails to load

> In 2.0, `data/stoneholm/loot_table/cleric.json` fails to load on 1.21.1, because `minecraft:set_nbt` no longer exists. For the five potions, use `{"function": "minecraft:set_potion", "id": "minecraft:regeneration"}` and so on. No structure seems to use the table: `poi/cleric_01.nbt` has no chest.

## Create: Bionics: ten recipes fail to load

> In 2.1.1 on 1.21.1:
>
> - `recipe/milling/diorite.json` uses `"item"` in its result, which is now `"id"`, and `"processingTime"`, which is now `"processing_time"`.
> - Nine organ recipes give results in the namespace `noyoudon't`, which is not valid because of the apostrophe. At least `organ_chimney_item` is also not registered. If the recipes are meant to be disabled, removing the files avoids the errors.

## Create Springs: two sequenced assembly recipes fail to load

> In 1.2.1 for NeoForge 1.21.1, `sequenced_assembly/pse` and `sequenced_assembly/punchcard` fail to load. Results use `"item"`, which is now `"id"`, and `"transitionalItem"` is now `"transitional_item"` with an `"id"`. The last step of `pse` also names `incomplete_punchcard`, which looks copied from the other recipe.

## Tracks: ids with a capital letter

> In 1.0.1 for NeoForge 1.21.1, three loot tables (`suspension_track`, `track_drive_wheel`, `track_mount`) and three tag files use the namespace `Tracks:`. Ids must be lower case, so all six fail to load.

Evidence for the last five: [run 52846138054](https://github.com/alexpitcher/AllTheCreate/actions/runs/52846138054).
