# Data errors in the combined pack

What the lines in [the server baseline](../tests/baseline/server.txt) mean in play. Causes come from the log of [combined run 52846138054](https://github.com/alexpitcher/AllTheCreate/actions/runs/52846138054). The client baseline has the same causes, plus `settlements:allows_founding`, which only fails on a client.

## Harmless: content for a mod or block we do not have

| Entries | Cause |
|---|---|
| 256 `dndecor`, 16 `create_connected` loot tables | Dye Depot colours. Those blocks are not registered without Dye Depot |
| 31 `create_bb`, 14 `railways` data map entries | Bogey blocks that are not registered |
| 8 `create_ironworks` smithing recipes | Need Better Smithing Upgrades |
| 2 `create_ironworks` data files | Malformed JSON for Create: Dreams and Desires |
| `createcafe` altar and mana infusion recipes | Need Blood Magic and Botania |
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

## Broken for players and not fixed yet

Except for Stoneholm, the results use the old `item` key instead of `id`. A fix needs each original recipe, which the log does not show in full.

| Entry | Effect |
|---|---|
| `create_extra_casing:washing/green_copper_casing` | Cannot wash this casing back to copper casing |
| `createbionics:milling/diorite` | The milling recipe that gives quartz is missing |
| `createsprings:sequenced_assembly/pse` | Portative steam engine cannot be assembled this way |
| `createsprings:sequenced_assembly/punchcard` | Punchcard cannot be assembled this way |
| `stoneholm:cleric` | Cleric chests in Stoneholm villages are empty. Uses the removed `set_nbt` loot function |

## Not understood yet

| Entries | What is known |
|---|---|
| 3 `tracks` loot tables | Ids are written `Tracks:`, so the tables fail to load. The items exist, but there is no block `tracks:suspension_track` ([run 52853968857](https://github.com/alexpitcher/AllTheCreate/actions/runs/52853968857)), so these tables may be leftovers. Next: list the mod's blocks and check what they drop |
| 3 `tracks` tag files | Same cause. The blocks meant here may not need the right tool to mine |
