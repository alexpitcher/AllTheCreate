# Data errors in the combined pack

What the lines in [the server baseline](../tests/baseline/server.txt) mean in play. Causes come from the log of [combined run 52846138054](https://github.com/alexpitcher/AllTheCreate/actions/runs/52846138054). The client baseline has the same causes, plus `settlements:allows_founding`, which only fails on a client, and 276 `railways` loot tables for tracks made of wood from mods we do not have. On the server, a [datapack filter](../overrides/datapacks/railways-absent-woods) removes those.

## Harmless: content for a mod or block we do not have

| Entries | Cause |
|---|---|
| 256 `dndecor`, 16 `create_connected` loot tables | Dye Depot colours. Those blocks are not registered without Dye Depot |
| 31 `create_bb` data map entries | Bogey blocks that are not registered |
| 8 `create_ironworks` smithing recipes | Need Better Smithing Upgrades |
| 2 `create_ironworks` data files | Malformed JSON for Create: Dreams and Desires |
| `createcafe` altar and mana infusion recipes | Need Blood Magic and Botania |
| 10 `idas` chest loot tables | Items from Ars Nouveau and Ice and Fire, which we do not have. They belong to structures or variants named for those mods |
| 4 `idas:has_structure` biome tags | Biomes from mods we do not have |
| `createcafe:mixing/blood_tea_mixing` | Uses `c:foods/blood_orange` as an item id. Blood oranges come from another mod |

## Broken in the mod: needs a fix from its author

A datapack cannot add the missing items.

| Entries | Cause |
|---|---|
| `aerocables:rs_cable` | Item not registered |
| `create_better_motors` loot table and `reggarfonite` tag | Items not registered |
| `createbionics` anole loot table, `simple_engine` | Items not registered |
| 6 `createbionics` advancements | Only unlock recipes in the recipe book. Their requirements name criteria that they do not define |
| 9 `createbionics` organ recipes | Results use the invalid namespace `noyoudon't`. At least `organ_chimney_item` is also not registered |
| `mechanical_botany` coffee | `createcafe:coffee_seeds` not registered |

## Fixed

| Entries | Fix |
|---|---|
| `create_extra_casing:washing/green_copper_casing` | The result used the old `item` key. The casing washes back to a copper casing again. In [recipe_fixes](../overrides/datapacks/recipe_fixes), like the rows below |
| `createbionics:milling/diorite` | Same cause, and `processingTime` is now `processing_time`. Diorite mills to 2 quartz |
| `createsprings:sequenced_assembly/pse`, `punchcard` | Same cause, and `transitionalItem` is now `transitional_item`. They load only with Create Springs installed: without it, Create stops the server because the ingredients are missing |
| `stoneholm:cleric` | `set_nbt` is now `set_potion`. No structure in Stoneholm 2.0 uses this table and its cleric room has no chest, so players see no change |

Contents, amounts and chances are the mods' own. The Springs recipes were taken from the log of the run above, which prints them in full; the others from the pinned JARs. These fixes are not in the client baseline, because datapacks reach only a dedicated server.

## Not understood yet

| Entries | What is known |
|---|---|
| 3 `tracks` loot tables | Ids are written `Tracks:`, so the tables fail to load. The items exist, but there is no block `tracks:suspension_track` ([run 52853968857](https://github.com/alexpitcher/AllTheCreate/actions/runs/52853968857)), so these tables may be leftovers. Next: list the mod's blocks and check what they drop |
| 3 `tracks` tag files | Same cause. The blocks meant here may not need the right tool to mine |

15 `garnished:dye_blowing/quark` recipes named items Quark does not have (`indigo_*` and `violet_*` for blue and magenta, `purple_*` corundum for violet). [recipe_fixes](../overrides/datapacks/recipe_fixes) points them at Quark's own names.

[recipe_fixes](../overrides/datapacks/recipe_fixes) also covers the first industry batch: Vintage's 85 Crafts & Additions rolling recipes use the old `input`/`result` keys, 7 Create Compressed recipes use the old item and fluid keys, and one empty recipe in More Automation and one loot table for a render-only block in Stuff 'N Additions are replaced.
The second exploration batch adds one more: a placeholder recipe in Old Infrastructure that names an item nothing registers is turned off.
