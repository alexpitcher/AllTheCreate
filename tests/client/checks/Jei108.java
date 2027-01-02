package checks;

import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import checks.lib.Jei;
import mezz.jei.api.ingredients.ITypedIngredient;
import mezz.jei.api.recipe.RecipeIngredientRole;
import mezz.jei.api.recipe.category.IRecipeCategory;
import net.minecraft.client.Minecraft;

/** Issue 108: every Garnished and Create Egg Production page, its slots, and the R and U lookups that reach it. */
public class Step implements Consumer<Minecraft> {
    private static final List<String> MODS = List.of("garnished", "createeggproduction", "create_egg_production");
    private int failures;

    @Override
    public void accept(Minecraft mc) {
        var mine = Jei.categories(false).stream()
                .filter(c -> MODS.contains(c.getRecipeType().getUid().getNamespace())).toList();
        Probe.log("categories " + mine.size());
        for (var category : mine) {
            check(category);
        }
        // Recipes the server loaded from these mods that JEI shows nowhere.
        var listed = Jei.listed();
        var server = mc.getSingleplayerServer().getRecipeManager().getRecipes();
        for (String mod : List.of("garnished", "garnished_additions", "create_egg_production", "createeggproduction")) {
            var loaded = server.stream().filter(r -> r.id().getNamespace().equals(mod)).toList();
            var missing = loaded.stream().filter(r -> !listed.containsKey(r.id()))
                    .map(r -> r.id().getPath() + "[" + net.minecraft.core.registries.BuiltInRegistries.RECIPE_TYPE
                            .getKey(r.value().getType()) + "]").sorted().toList();
            Probe.log("mod " + mod + ": server recipes " + loaded.size() + ", not listed by JEI " + missing.size() + " " + missing);
        }
        Probe.log("page failures " + failures);
        // One screenshot of each category as a player sees it.
        var actions = new java.util.ArrayList<Runnable>();
        for (var category : mine) {
            var uid = category.getRecipeType().getUid();
            actions.add(() -> Jei.runtime().getRecipesGui().showTypes(List.of(category.getRecipeType())));
            actions.add(() -> Probe.shot("108-" + uid.getNamespace() + "-" + uid.getPath().replace('/', '_')));
        }
        actions.add(() -> mc.setScreen(null));
        Probe.sequence(12, actions);
    }

    private <T> void check(IRecipeCategory<T> category) {
        var recipes = Jei.recipes(category);
        int broken = 0, looked = 0;
        String sample = null;
        for (T recipe : recipes) {
            try {
                var in = Jei.slots(category, recipe, RecipeIngredientRole.INPUT);
                var out = Jei.slots(category, recipe, RecipeIngredientRole.OUTPUT);
                var id = category.getRegistryName(recipe);
                if (sample == null) {
                    sample = id + " in=" + Jei.describe(in) + " out=" + Jei.describe(out)
                            + " station=" + Jei.describe(Jei.slots(category, recipe, RecipeIngredientRole.CATALYST));
                }
                if (in.isEmpty() || in.stream().anyMatch(List::isEmpty) || out.isEmpty() || out.stream().anyMatch(List::isEmpty)) {
                    broken++;
                    Probe.log("  EMPTY SLOT " + id + " in=" + Jei.describe(in) + " out=" + Jei.describe(out));
                }
                for (var slot : out) {
                    looked++;
                    if (!slot.isEmpty() && !finds(category, recipe, RecipeIngredientRole.OUTPUT, slot.get(0))) {
                        broken++;
                        Probe.log("  R MISSES " + id + " " + Jei.name(slot.get(0)));
                    }
                }
                for (var slot : in) {
                    looked++;
                    if (!slot.isEmpty() && !finds(category, recipe, RecipeIngredientRole.INPUT, slot.get(0))) {
                        broken++;
                        Probe.log("  U MISSES " + id + " " + Jei.name(slot.get(0)));
                    }
                }
            } catch (Exception failure) {
                broken++;
                Probe.log("  THREW " + category.getRegistryName(recipe) + " " + failure);
            }
        }
        failures += broken + (recipes.isEmpty() ? 1 : 0);
        Probe.log(category.getRecipeType().getUid() + " \"" + category.getTitle().getString() + "\": " + recipes.size()
                + " recipes, " + looked + " lookups, " + broken + " failures\n  e.g. " + sample);
    }

    private static <T, V> boolean finds(IRecipeCategory<T> category, T recipe, RecipeIngredientRole role, ITypedIngredient<V> ingredient) {
        return Jei.finds(category.getRecipeType(), recipe, role, ingredient);
    }
}
