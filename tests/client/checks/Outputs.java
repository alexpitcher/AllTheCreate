package checks;

import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.neoforged.fml.ModList;

/** Issue 135: a loaded recipe must give something. Create accepts an output item that does not exist and gives air. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) throws RuntimeException {
        for (String id : java.util.List.of("vintage:aluminum_rod", "vintage:aluminum_sheet", "tfmg:aluminum_sheet", "createaddition:iron_rod")) {
            Probe.log(id + " exists " + BuiltInRegistries.ITEM.containsKey(net.minecraft.resources.ResourceLocation.parse(id)));
        }
        var root = ModList.get().getModFileById("atccompat").getFile().findResource("datapacks");
        var manager = mc.getSingleplayerServer().getRecipeManager();
        int checked = 0;
        var ours = new java.util.ArrayList<String>();
        var all = new java.util.TreeMap<String, Integer>();
        for (var holder : manager.getRecipes()) {
            if (!(holder.value() instanceof com.simibubi.create.content.processing.recipe.ProcessingRecipe<?, ?> recipe)) {
                continue;
            }
            checked++;
            boolean nothing = recipe.getFluidResults().isEmpty()
                    && recipe.getRollableResults().stream().allMatch(o -> o.getStack().isEmpty());
            if (!nothing) {
                continue;
            }
            all.merge(holder.id().getNamespace(), 1, Integer::sum);
            var id = holder.id();
            for (String pack : java.util.List.of("data_errors", "recipe_fixes")) {
                if (java.nio.file.Files.exists(root.resolve(pack + "/data/" + id.getNamespace() + "/recipe/" + id.getPath() + ".json"))) {
                    ours.add(id.toString());
                }
            }
        }
        Probe.log("processing recipes " + checked + ", giving nothing by namespace " + all);
        all.clear();
        for (var holder : manager.getRecipes()) {
            if (holder.value() instanceof com.simibubi.create.content.processing.recipe.ProcessingRecipe<?, ?> r && r.getFluidResults().isEmpty()
                    && r.getRollableResults().stream().allMatch(o -> o.getStack().isEmpty())) {
                boolean feeds = r.getIngredients().stream().allMatch(i -> java.util.Arrays.stream(i.getItems()).anyMatch(s -> !s.isEmpty() && !s.is(net.minecraft.world.item.Items.BARRIER)));
                Probe.log("  empty " + holder.id() + " " + BuiltInRegistries.RECIPE_TYPE.getKey(r.getType()) + " takes real items " + (feeds && !r.getIngredients().isEmpty())
                        + " " + r.getIngredients().stream().map(i -> i.getItems().length == 0 ? "-" : i.getItems()[0].getItem().toString()).distinct().toList());
            }
        }
        for (var k : BuiltInRegistries.ITEM.keySet()) {
            if (k.getPath().matches("(aluminum|platinum|cast_iron)_(rod|sheet|plate|wire)|durasteel_charm|.*durasteel.*charm.*")) {
                Probe.log("  item " + k);
            }
        }
        Probe.log("of those, repaired by us " + ours.size() + " " + ours);
    }
}
