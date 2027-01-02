package checks;

import java.util.ArrayList;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.inventory.CraftingMenu;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.neoforged.fml.ModList;

/** Issue 135: craft every repaired crafting-table recipe in a real crafting menu, and list what is left for machines. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var root = ModList.get().getModFileById("atccompat").getFile().findResource("datapacks");
        server.submit(() -> {
            var player = server.getPlayerList().getPlayers().get(0);
            var machines = new java.util.TreeMap<String, java.util.List<String>>();
            var failed = new ArrayList<String>();
            int crafted = 0;
            var byMod = new java.util.TreeMap<String, Integer>();
            for (var holder : server.getRecipeManager().getRecipes()) {
                var id = holder.id();
                boolean ours = java.util.stream.Stream.of("data_errors", "recipe_fixes").anyMatch(pack -> java.nio.file.Files
                        .exists(root.resolve(pack + "/data/" + id.getNamespace() + "/recipe/" + id.getPath() + ".json")));
                if (!ours) {
                    continue;
                }
                if (!(holder.value() instanceof CraftingRecipe recipe)) {
                    machines.computeIfAbsent(BuiltInRegistries.RECIPE_TYPE.getKey(holder.value().getType()).toString(),
                            k -> new ArrayList<>()).add(id.toString());
                    continue;
                }
                var menu = new CraftingMenu(99, player.getInventory(), net.minecraft.world.inventory.ContainerLevelAccess
                        .create(player.level(), player.blockPosition()));
                var ingredients = recipe.getIngredients();
                int width = recipe instanceof ShapedRecipe shaped ? shaped.getWidth() : 3;
                for (int i = 0; i < ingredients.size(); i++) {
                    var items = ingredients.get(i).getItems();
                    if (items.length > 0) {
                        menu.getSlot(1 + (i / width) * 3 + i % width).set(items[0].copy());
                    }
                }
                menu.slotsChanged(menu.getSlot(1).container);
                ItemStack result = menu.getSlot(0).getItem().copy();
                ItemStack wanted = recipe.getResultItem(player.level().registryAccess());
                if (result.isEmpty() || !ItemStack.isSameItem(result, wanted)) {
                    failed.add(id + " gave " + result + " wanted " + wanted);
                } else {
                    menu.getSlot(0).onTake(player, result);
                    crafted++;
                    byMod.merge(id.getNamespace(), 1, Integer::sum);
                }
                for (int i = 0; i <= 9; i++) {
                    menu.getSlot(i).set(ItemStack.EMPTY);
                }
            }
            Probe.log("135 crafted in a crafting menu " + crafted + " " + byMod);
            Probe.log("135 failed " + failed);
            machines.forEach((type, ids) -> Probe.log("135 " + type + " " + ids.size() + " e.g. "
                    + ids.stream().collect(java.util.stream.Collectors.groupingBy(i -> i.split(":")[0], java.util.TreeMap::new,
                            java.util.stream.Collectors.toList())).values().stream().map(v -> v.get(0)).toList()));
        }).join();
    }
}
