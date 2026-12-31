# Bugs in other mods, and how we fix them

We fix these ourselves and send no reports to the authors. Order of preference: a newer version of the mod, then a config or datapack in [overrides](../overrides/README.md), then code in [atccompat](../compat/README.md). We never change or ship another mod's JAR. "Newest" was checked on 2026-12-31 for Minecraft 1.21.1 with NeoForge.

| Mod | Bug | Our fix | State |
|---|---|---|---|
| Rota Roads 2.6.0 (newest) | Biome lookups outside the area being generated stalled the server | `WorldGenRegionMixin` | Fixed |
| Autonomous Colonies 0.4.4 (newest) | Dedicated servers refused every player and could not open the shop, because only the client registers a network channel the mod requires | `ColonyShopChannel` | Fixed |
| Create Aeronautics: Discovery 2.4.0 | Each new airship froze the server for over 10 seconds while its chunks generated | `ForcedChunkManagerMixin` | Fixed. Longest pause in the client join: 0.6 seconds |
| Create Frequency 0.7.2 (newest) | Did not load on a dedicated server | `FrequencyEntryMixin`, `FrequencyNetworkHandlerMixin` | Fixed |
| Better Than Village 0.1.1 | Crashed the server when it met a Settlements villager | `BrainMixin` | Fixed |
| Create: Extra Casing 4.0.4 (newest) | Green copper casing could not be washed | `recipe_fixes` datapack | Fixed |
| Create: Bionics 2.1.1 | Diorite did not mill, ten other recipes and the Anole's drops failed to load, and the Seeker and Matchbox could not be created at all | Updated to 2.5.3, which fixes all of these | Fixed |
| Create: Bionics 2.5.3 (newest) | Creating its unfinished Organ robot stops a dedicated server. Its parts have no recipe, so this takes creative mode, a command or another mod | `OrganEntityMixin` | Fixed |
| Create: Bionics 2.5.3 (newest) | A wrong item id emptied Create's `upright_on_belt` tag, so bottles and other upright items would lie flat on belts | An alias for the id, in `AtcCompat` | Fixed |
| Create Springs 1.2.1 (newest) | Portative steam engine and punchcard could not be assembled | `recipe_fixes` datapack | Fixed. Loading is tested, assembling one is not |
| Stoneholm 2.0 | Cleric loot table fails to load. No structure uses it, so players notice nothing | `recipe_fixes` datapack | Fixed. 3.1.3 still has the bug |
| Tracks 1.0.1 (newest) | The track mount dropped nothing and no tool was right for it | `tracks_fixes` datapack | Fixed. Three errors about the mod's own tag files stay in the log, because a datapack can add to a tag but not remove a bad file |

"Newest" for the CurseForge mods comes from a web search, since our cloud sessions cannot open CurseForge. Better Than Village's newest version is not known.

When you update one of these mods, try the pack without the fix. If the bug is gone, delete the fix and its row. What the remaining lines in the logs mean is in [DATA_ERRORS.md](DATA_ERRORS.md).
