package checks;

import java.nio.file.Files;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.level.block.Blocks;

/**
 * Issues 39 to 41: for the namespaces listed in added-namespaces.txt ("namespace issue" a line), every recipe's
 * ingredients exist, crafting recipes produce their item in a grid, and every block can be placed and left to tick.
 */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var level = server.overworld();
        Map<String, String> wanted = new LinkedHashMap<>();
        try {
            for (var line : Files.readAllLines(Probe.DIR.resolve("added-namespaces.txt"))) {
                var parts = line.split(" ");
                wanted.put(parts[0], parts[1]);
            }
        } catch (Exception failure) {
            throw new IllegalStateException(failure);
        }
        var placed = new LinkedHashMap<BlockPos, net.minecraft.resources.ResourceLocation>();
        server.submit(() -> {
            Map<String, int[]> counts = new java.util.TreeMap<>(); // recipes, crafted, bad
            for (var holder : server.getRecipeManager().getRecipes()) {
                var id = holder.id();
                if (!wanted.containsKey(id.getNamespace())) continue;
                var count = counts.computeIfAbsent(id.getNamespace(), k -> new int[3]);
                count[0]++;
                var recipe = holder.value();
                try {
                    var empty = recipe.getIngredients().stream().filter(i -> i != Ingredient.EMPTY)
                            .anyMatch(i -> i.getItems().length == 0 || i.getItems()[0].is(Items.BARRIER));
                    if (empty) {
                        count[2]++;
                        Probe.log("BADRECIPE no item for an ingredient: " + id);
                        continue;
                    }
                    if (recipe instanceof CraftingRecipe crafting && !recipe.isSpecial() && !recipe.getIngredients().isEmpty()) {
                        var ingredients = recipe.getIngredients();
                        int width = recipe instanceof ShapedRecipe shaped ? shaped.getWidth() : Math.min(3, ingredients.size());
                        int height = recipe instanceof ShapedRecipe shaped ? shaped.getHeight() : (ingredients.size() + 2) / 3;
                        List<ItemStack> grid = new ArrayList<>();
                        for (int i = 0; i < width * height; i++) {
                            var ingredient = i < ingredients.size() ? ingredients.get(i) : Ingredient.EMPTY;
                            grid.add(ingredient == Ingredient.EMPTY || ingredient.isEmpty() ? ItemStack.EMPTY : ingredient.getItems()[0].copyWithCount(1));
                        }
                        var input = CraftingInput.of(width, height, grid);
                        if (crafting.matches(input, level) && !crafting.assemble(input, level.registryAccess()).isEmpty()) {
                            count[1]++;
                        } else {
                            count[2]++;
                            Probe.log("BADRECIPE does not craft: " + id);
                        }
                    }
                } catch (Exception failure) {
                    count[2]++;
                    Probe.log("BADRECIPE " + id + " " + failure.getClass().getSimpleName());
                }
            }
            counts.forEach((namespace, c) -> Probe.log("RECIPES " + wanted.get(namespace) + " " + namespace + " " + c[0] + " crafted " + c[1] + " bad " + c[2]));
        }).join();
        server.submit(() -> {
            int i = 0, errors = 0;
            for (var block : BuiltInRegistries.BLOCK) {
                var id = BuiltInRegistries.BLOCK.getKey(block);
                if (!wanted.containsKey(id.getNamespace())) continue;
                var at = new BlockPos(1000 + (i % 40) * 3, 10, 1000 + (i / 40) * 3);
                i++;
                try {
                    level.getChunkAt(at);
                    level.setChunkForced(at.getX() >> 4, at.getZ() >> 4, true);
                    level.setBlock(at.below(), Blocks.STONE.defaultBlockState(), 3);
                    level.setBlock(at, block.defaultBlockState(), 3);
                    placed.put(at, id);
                } catch (Exception failure) {
                    errors++;
                    Probe.log("BADBLOCK " + id + " " + failure);
                }
            }
            Probe.log("BLOCKS placed " + placed.size() + " failed " + errors);
            mc.execute(() -> { });
        }).join();
        int[] ticks = {0};
        Probe.until(() -> {
            if (++ticks[0] < 600) return false;
            server.submit(() -> {
                int gone = 0;
                for (var entry : placed.entrySet()) {
                    if (level.getBlockState(entry.getKey()).isAir()) gone++;
                    else level.removeBlock(entry.getKey(), false);
                }
                level.getForcedChunks().longStream().boxed().toList().forEach(chunk -> level.setChunkForced(
                        net.minecraft.world.level.ChunkPos.getX(chunk), net.minecraft.world.level.ChunkPos.getZ(chunk), false));
                Probe.log("BLOCKS ran 600 ticks; " + gone + " broke or fell without support");
            }).join();
            return true;
        });
    }
}
