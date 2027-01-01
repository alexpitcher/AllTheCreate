# Data errors in the combined pack

What the lines in [the server baseline](../tests/baseline/server.txt) mean in play. Causes come from the log of [combined run 52846138054](https://github.com/alexpitcher/AllTheCreate/actions/runs/52846138054). Both game sides load atccompat's datapacks, so a fixed line leaves both baselines. The client baseline also keeps `settlements:allows_founding`, which only fails on a client. The [railways filter](../compat/src/main/resources/datapacks/railways-absent-woods) removes the loot tables for tracks made of wood from mods we do not have.

## Fixed in the data_errors datapack

[data_errors](../compat/src/main/resources/datapacks/data_errors) overrides each file that failed to load. Content for a block or mod we do not have now carries a load condition, so it comes back if that is added. Typos and old formats are corrected: the Blood Tea mixing recipe, shiba breeding, the tin decompacting files, three Train Utilities advancements, two IDAS spawner lists and the IDAS biome tags. Datapacks now ship inside atccompat, so they reach single-player too.

The tables below record what the causes were.

## Content for a mod or block we do not have

| Entries | Cause |
|---|---|
| 256 `dndecor`, 16 `create_connected` loot tables | Dye Depot colours. Those blocks are not registered without Dye Depot |
| 8 `create_ironworks` smithing recipes | Need Better Smithing Upgrades |
| 2 `create_ironworks` data files | Malformed JSON for Create: Dreams and Desires |
| `createcafe` altar and mana infusion recipes | Need Blood Magic and Botania |
| 10 `idas` chest loot tables | Items from Ars Nouveau and Ice and Fire, which we do not have. They belong to structures or variants named for those mods |
| 4 `idas:has_structure` biome tags | Biomes from mods we do not have |
| `createcafe:mixing/blood_tea_mixing` | Uses `c:foods/blood_orange` as an item id. Blood oranges come from another mod |

## Unfinished in the mod: nothing to repair

The items do not exist in the mod, so there is nothing a player is missing.

| Entries | Cause |
|---|---|
| `aerocables:rs_cable` | Item not registered |
| `create_better_motors` loot table and `reggarfonite` tag | Items not registered |
| `mechanical_botany` coffee | `createcafe:coffee_seeds` not registered |

## Fixed

| Entries | Fix |
|---|---|
| `createbionics` recipes, loot table and advancements | Bionics 2.5.3 no longer has these errors |
| `tracks` loot tables | Ids were written `Tracks:`. In [tracks_fixes](../compat/src/main/resources/datapacks/tracks_fixes) |
| `create_extra_casing:washing/green_copper_casing` | The result used the old `item` key. The casing washes back to a copper casing again. In [recipe_fixes](../compat/src/main/resources/datapacks/recipe_fixes), like the rows below |
| `createsprings:sequenced_assembly/pse`, `punchcard` | Same cause, and `transitionalItem` is now `transitional_item`. They load only with Create Springs installed: without it, Create stops the server because the ingredients are missing |
| `stoneholm:cleric` | `set_nbt` is now `set_potion`. No structure in Stoneholm 2.0 uses this table and its cleric room has no chest, so players see no change |

Contents, amounts and chances are the mods' own. The Springs recipes were taken from the log of the run above, which prints them in full; the others from the pinned JARs. These fixes are not in the client baseline, because datapacks reach only a dedicated server.

## Fixed, but still in the log

| Entries | Why |
|---|---|
| 3 `tracks` tag files | Ids are written `Tracks:`. `tracks_fixes` adds the right ones and atccompat corrects the names as the files are read, so they no longer error |

15 `garnished:dye_blowing/quark` recipes named items Quark does not have (`indigo_*` and `violet_*` for blue and magenta, `purple_*` corundum for violet). [recipe_fixes](../compat/src/main/resources/datapacks/recipe_fixes) points them at Quark's own names.

[recipe_fixes](../compat/src/main/resources/datapacks/recipe_fixes) also covers the first industry batch: Vintage's 85 Crafts & Additions rolling recipes use the old `input`/`result` keys, 7 Create Compressed recipes use the old item and fluid keys, and one empty recipe in More Automation and one loot table for a render-only block in Stuff 'N Additions are replaced.
The second exploration batch adds one more: a placeholder recipe in Old Infrastructure that names an item nothing registers is turned off.
The second industry batch: a treadmill recipe and Enchantment Industry Plus's ink grinding recipe name things nothing registers and are turned off, a treadmill loot table is emptied, and one More Features recipe gets the current fluid key.
Create: Stabilized's bearing dropped an item that does not exist, so its loot table now drops the bearing. New Beginnings' schematic chest uses the 1.20 item format; it is emptied, which is what the broken file gave anyway.
