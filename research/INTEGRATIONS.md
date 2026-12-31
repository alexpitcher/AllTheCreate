# Links between mods

Data that makes the pack's mods accept each other's materials. It lives in [`compat/src/main/resources/data`](../compat/src/main/resources/data), so it ships with `atccompat` in every world. Tag entries are optional and nothing replaces another mod's file.

| Link | Effect |
|---|---|
| Create: Metallurgy molten iron, gold, copper, zinc, brass, bronze, steel and netherite → `c:molten_*` | Usable in Blazing Hot casting and alloying, TFMG casting and Big Cannons cannon casts. All use 90 mB per ingot |
| Petrochem, Solarpunk and Deep Seas oxygen, Petrochem and Solarpunk hydrogen, Petrochem chlorine → `c:*` | Northstar can breathe, condense and react them |
| Petrochem kerosene → Northstar fuel type | Rocket fuel, at the value Northstar gives TFMG kerosene |
| Smog refined oil → `c:refined_fuel` | Runs Loconautics engines. No mod filled this tag |
| Ratatouille bio-gas → `c:bio_gas`, plus a burning recipe | Runs Crafts & Additions' liquid burner. Its own recipe is in a folder Minecraft 1.21 does not read |
| Solarpunk hemp seed oil → `c:plantoil` | Runs Diesel Generators and Turbines |
| Solarpunk fertilisers → `sliceanddice:fertilizer` | Work in Slice & Dice sprinklers |
| Resourceful Refinement coolant → `c:cooling_fluid` | Cools Create Data Centers |
| `c:diesel`, `c:kerosene`, `c:lpg` → `tfmg:firebox_fuel` | TFMG fireboxes burn every mod's version |
| Plastic sheets → `c:plates/plastic` | TFMG plastic pipes can be crafted |
| `c:dyes/<colour>` → `c:<colour>_dyes` | Interiors chairs can be redyed |
| `c:glass_blocks` → `c:glass` | Bells & Whistles metro windows can be crafted |

The full pack's in-game checks run a diesel engine on hemp seed oil, a Northstar engine on Petrochem and on Solarpunk hydrogen, a firebox on Petrochem kerosene, a liquid burner on bio-gas and a sprinkler on Solarpunk fertiliser. The Loconautics engine, rocket, breathing and Data Centers cooling links are only checked as data.

Links run one way: Metallurgy's own recipes name its own fluids, so it does not take other mods' molten metal.

TFMG deliberately turns off pressing molten metal into ingots in a basin, including for Big Cannons. Use a casting machine.

To find more, compare `tags.csv`, `recipes.csv` and `registry.csv` in an `inventory-combined` artifact: look for tags a recipe needs that have no members, and for the same material under several IDs. Check amounts match before sharing a metal, or players can duplicate it.
