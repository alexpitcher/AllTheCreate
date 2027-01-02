package checks.lib;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import atcprobe.Probe;
import mezz.jei.api.neoforge.NeoForgeTypes;
import mezz.jei.api.constants.VanillaTypes;
import mezz.jei.api.ingredients.ITypedIngredient;
import mezz.jei.api.recipe.RecipeIngredientRole;
import mezz.jei.api.recipe.RecipeType;
import mezz.jei.api.recipe.category.IRecipeCategory;
import mezz.jei.api.runtime.IJeiRuntime;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.fluids.FluidStack;

/** What the running JEI shows. */
public final class Jei {
    public static IJeiRuntime runtime() {
        return Probe.jei;
    }

    public static List<IRecipeCategory<?>> categories(boolean includeHidden) {
        var lookup = runtime().getRecipeManager().createRecipeCategoryLookup();
        if (includeHidden) {
            lookup.includeHidden();
        }
        return lookup.get().toList();
    }

    public static <T> List<T> recipes(IRecipeCategory<T> category) {
        return runtime().getRecipeManager().createRecipeLookup(category.getRecipeType()).get().toList();
    }

    /** Every recipe id JEI lists, with the categories that list it. */
    public static Map<ResourceLocation, List<ResourceLocation>> listed() {
        Map<ResourceLocation, List<ResourceLocation>> found = new HashMap<>();
        for (var category : categories(false)) {
            add(found, category);
        }
        return found;
    }

    private static <T> void add(Map<ResourceLocation, List<ResourceLocation>> found, IRecipeCategory<T> category) {
        for (T recipe : recipes(category)) {
            var id = category.getRegistryName(recipe);
            if (id != null) {
                found.computeIfAbsent(id, k -> new ArrayList<>()).add(category.getRecipeType().getUid());
            }
        }
    }

    /** The slots of one recipe page with one role, each holding what it cycles through. */
    public static <T> List<List<ITypedIngredient<?>>> slots(IRecipeCategory<T> category, T recipe, RecipeIngredientRole role) {
        var layout = runtime().getRecipeManager().createRecipeLayoutDrawable(category, recipe,
                runtime().getJeiHelpers().getFocusFactory().getEmptyFocusGroup()).orElseThrow();
        return layout.getRecipeSlotsView().getSlotViews(role).stream()
                .map(slot -> slot.getAllIngredients().<ITypedIngredient<?>>map(i -> i).toList()).toList();
    }

    public static String name(ITypedIngredient<?> ingredient) {
        var item = ingredient.getIngredient(VanillaTypes.ITEM_STACK);
        if (item.isPresent()) {
            ItemStack stack = item.get();
            return BuiltInRegistries.ITEM.getKey(stack.getItem()) + (stack.getCount() > 1 ? " x" + stack.getCount() : "");
        }
        var fluid = ingredient.getIngredient(NeoForgeTypes.FLUID_STACK);
        if (fluid.isPresent()) {
            FluidStack stack = fluid.get();
            return BuiltInRegistries.FLUID.getKey(stack.getFluid()) + " " + stack.getAmount() + "mB";
        }
        return ingredient.getType().getUid() + ":" + ingredient.getIngredient();
    }

    public static String describe(List<List<ITypedIngredient<?>>> slots) {
        var out = new ArrayList<String>();
        for (var slot : slots) {
            if (slot.isEmpty()) {
                out.add("(empty)");
            } else {
                out.add(name(slot.get(0)) + (slot.size() > 1 ? " (or " + (slot.size() - 1) + " more)" : ""));
            }
        }
        return out.toString();
    }

    /** Whether looking up this ingredient the way a player would (R or U) leads back to the recipe. */
    public static <T, V> boolean finds(RecipeType<T> type, T recipe, RecipeIngredientRole role, ITypedIngredient<V> ingredient) {
        var focus = runtime().getJeiHelpers().getFocusFactory().createFocus(role, ingredient);
        boolean category = runtime().getRecipeManager().createRecipeCategoryLookup().limitFocus(List.of(focus)).get()
                .anyMatch(c -> c.getRecipeType().equals(type));
        return category && runtime().getRecipeManager().createRecipeLookup(type).limitFocus(List.of(focus)).get()
                .anyMatch(r -> r == recipe);
    }
}
