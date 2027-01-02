package checks;

import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import checks.lib.Jei;
import mezz.jei.api.recipe.RecipeIngredientRole;
import mezz.jei.api.recipe.category.IRecipeCategory;
import net.minecraft.client.Minecraft;

/** Issue 139: every Ratatouille and Fried Delights page holds its mod's recipes and R and U reach them. */
public class Step implements Consumer<Minecraft> {
    private final List<Runnable> screens = new java.util.ArrayList<>();

    @Override
    public void accept(Minecraft mc) {
        var server = new java.util.TreeMap<String, Integer>();
        mc.getSingleplayerServer().getRecipeManager().getRecipes().forEach(r -> {
            String type = String.valueOf(net.minecraft.core.registries.BuiltInRegistries.RECIPE_TYPE.getKey(r.value().getType()));
            if (type.startsWith("ratatouille")) {
                server.merge(type, 1, Integer::sum);
            }
        });
        Probe.log("server " + server);
        for (var category : Jei.categories(false)) {
            if (category.getRecipeType().getUid().getNamespace().startsWith("ratatouille")) {
                check(category);
            }
        }
        screens.add(() -> mc.setScreen(null));
        Probe.sequence(15, screens);
    }

    private <T> void check(IRecipeCategory<T> category) {
        var uid = category.getRecipeType().getUid();
        var recipes = Jei.recipes(category);
        int lookups = 0, failures = 0;
        for (T recipe : recipes) {
            for (var role : List.of(RecipeIngredientRole.OUTPUT, RecipeIngredientRole.INPUT)) {
                var slot = Jei.slots(category, recipe, role).stream().filter(s -> !s.isEmpty()).findFirst();
                if (slot.isEmpty()) {
                    continue;
                }
                lookups++;
                if (!Jei.finds(category.getRecipeType(), recipe, role, slot.get().get(0))) {
                    failures++;
                }
            }
        }
        Probe.log(uid + ": " + recipes.size() + " recipes, " + lookups + " lookups, " + failures + " failures");
        if (!recipes.isEmpty()) {
            T first = recipes.get(0);
            screens.add(() -> Jei.runtime().getRecipesGui().showRecipes(category, List.of(first), List.of()));
            screens.add(() -> Probe.shot("139-" + uid.getNamespace() + "-" + uid.getPath().replace('/', '_')));
        }
    }
}
