package checks;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import atcprobe.Probe;
import checks.lib.Jei;
import mezz.jei.api.constants.VanillaTypes;
import mezz.jei.api.ingredients.ITypedIngredient;
import mezz.jei.api.ingredients.subtypes.ISubtypeManager;
import mezz.jei.api.ingredients.IIngredientHelper;
import mezz.jei.api.ingredients.IIngredientType;
import mezz.jei.api.ingredients.subtypes.UidContext;
import mezz.jei.api.neoforge.NeoForgeTypes;
import mezz.jei.api.recipe.RecipeIngredientRole;
import mezz.jei.api.recipe.category.IRecipeCategory;
import net.minecraft.client.Minecraft;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.fluids.FluidStack;

/** Issue 139: potion subtypes are told apart, and blank creative slots hide no item from JEI. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        potionFluids(mc);
        potionRecipes();
        creativeTabs(mc);
        search(mc);
    }

    /** A potion fluid as a player would name it: effect and bottle. */
    private static String key(FluidStack stack) {
        var contents = stack.get(DataComponents.POTION_CONTENTS);
        String potion = contents == null ? "none" : contents.potion().map(p -> p.getRegisteredName()).orElse("custom " + contents);
        String bottle = stack.getComponents().stream().filter(c -> c.type().toString().contains("bottle"))
                .map(c -> c.value().toString()).findFirst().orElse("");
        return BuiltInRegistries.FLUID.getKey(stack.getFluid()) + "|" + potion + "|" + bottle;
    }

    private static List<FluidStack> potions() {
        return Jei.runtime().getIngredientManager().getAllIngredients(NeoForgeTypes.FLUID_STACK).stream()
                .filter(f -> f.get(DataComponents.POTION_CONTENTS) != null).toList();
    }

    private void potionFluids(Minecraft mc) {
        var helper = Jei.runtime().getIngredientManager().getIngredientHelper(NeoForgeTypes.FLUID_STACK);
        var all = potions();
        var uids = new HashSet<>();
        var keys = new HashSet<String>();
        var names = new HashSet<String>();
        for (var stack : all) {
            uids.add(helper.getUid(stack, UidContext.Ingredient));
            keys.add(key(stack));
            names.add(stack.getHoverName().getString() + "|" + key(stack).split("\\|")[2]);
        }
        long registered = mc.level.registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.POTION).size();
        Probe.log("potion fluids in JEI " + all.size() + ", distinct uid " + uids.size() + ", distinct effect+bottle "
                + keys.size() + ", distinct name+bottle " + names.size() + ", potions registered " + registered);
        var fluidCounts = new LinkedHashMap<String, Integer>();
        all.forEach(s -> fluidCounts.merge(BuiltInRegistries.FLUID.getKey(s.getFluid()).toString(), 1, Integer::sum));
        Probe.log("  by fluid " + fluidCounts);
        all.stream().filter(s -> key(s).contains("healing")).forEach(s -> Probe.log("  " + key(s) + " \"" + s.getHoverName().getString() + "\""));
    }

    /** R and U on each potion fluid must only reach pages that really hold that potion. */
    private void potionRecipes() {
        var focuses = Jei.runtime().getJeiHelpers().getFocusFactory();
        var manager = Jei.runtime().getRecipeManager();
        var stats = new int[5];  // potions with R, with U, pages checked, wrong pages, potions with neither
        var wrong = new ArrayList<String>();
        var categories = new LinkedHashMap<String, Integer>();
        for (var stack : potions()) {
            var typed = Jei.runtime().getIngredientManager().createTypedIngredient(NeoForgeTypes.FLUID_STACK, stack);
            if (typed.isEmpty()) {
                wrong.add("not a typed ingredient " + key(stack));
                continue;
            }
            int found = 0;
            for (var role : List.of(RecipeIngredientRole.OUTPUT, RecipeIngredientRole.INPUT)) {
                var focus = focuses.createFocus(role, typed.get());
                var reached = manager.createRecipeCategoryLookup().limitFocus(List.of(focus)).get().toList();
                for (var category : reached) {
                    categories.merge(role + " " + category.getRecipeType().getUid(), 1, Integer::sum);
                    check(category, focus, role, stack, stats, wrong);
                }
                if (!reached.isEmpty()) {
                    stats[role == RecipeIngredientRole.OUTPUT ? 0 : 1]++;
                    found++;
                }
            }
            if (found == 0) {
                stats[4]++;
            }
        }
        Probe.log("potions reached by R " + stats[0] + ", by U " + stats[1] + ", by neither " + stats[4] + "; pages checked "
                + stats[2] + ", pages without the potion looked up " + wrong.size());
        Probe.log("  categories " + categories);
        wrong.stream().limit(20).forEach(w -> Probe.log("  WRONG " + w));
    }

    private static <T> void check(IRecipeCategory<T> category, mezz.jei.api.recipe.IFocus<?> focus, RecipeIngredientRole role,
                                  FluidStack wanted, int[] stats, List<String> wrong) {
        Jei.runtime().getRecipeManager().createRecipeLookup(category.getRecipeType()).limitFocus(List.of(focus)).get().forEach(recipe -> {
            stats[2]++;
            boolean holds = Jei.slots(category, recipe, role).stream().flatMap(List::stream)
                    .map(i -> i.getIngredient(NeoForgeTypes.FLUID_STACK)).flatMap(java.util.Optional::stream)
                    .anyMatch(f -> key(f).equals(key(wanted)));
            // Categories may match by item or catalyst rather than by a fluid slot of their own.
            if (!holds && !Jei.slots(category, recipe, role).isEmpty()) {
                wrong.add(role + " " + key(wanted) + " -> " + category.getRecipeType().getUid() + " " + category.getRegistryName(recipe));
            }
        });
    }

    private void creativeTabs(Minecraft mc) {
        CreativeModeTabs.tryRebuildTabContents(mc.player.connection.enabledFeatures(), true, mc.level.registryAccess());
        var ingredients = Jei.runtime().getIngredientManager();
        IIngredientHelper<ItemStack> helper = ingredients.getIngredientHelper(VanillaTypes.ITEM_STACK);
        var listed = new HashSet<Object>();
        ingredients.getAllItemStacks().forEach(s -> listed.add(helper.getUid(s, UidContext.Ingredient)));
        int tabs = 0, checked = 0, padded = 0, blanks = 0, absent = 0;
        for (CreativeModeTab tab : CreativeModeTabs.allTabs()) {
            if (tab.getType() != CreativeModeTab.Type.CATEGORY) {
                continue;
            }
            tabs++;
            var stacks = new ArrayList<>(tab.getDisplayItems());
            stacks.addAll(tab.getSearchTabDisplayItems());
            long empty = tab.getDisplayItems().stream().filter(ItemStack::isEmpty).count();
            var missing = new LinkedHashMap<String, Integer>();
            for (var stack : stacks) {
                if (stack.isEmpty()) {
                    continue;
                }
                checked++;
                if (!listed.contains(helper.getUid(stack, UidContext.Ingredient))) {
                    absent++;
                    missing.merge(BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(), 1, Integer::sum);
                }
            }
            var id = BuiltInRegistries.CREATIVE_MODE_TAB.getKey(tab);
            if (empty > 0) {
                padded++;
                blanks += empty;
                Probe.log("  padded tab " + id + ": " + empty + " blank, " + (tab.getDisplayItems().size() - empty)
                        + " items, " + missing.size() + " items not in JEI");
            }
            if (!missing.isEmpty()) {
                Probe.log("  ABSENT from JEI, tab " + id + " " + missing);
            }
        }
        Probe.log("creative tabs " + tabs + ", stacks checked " + checked + ", padded tabs " + padded + ", blank slots "
                + blanks + ", stacks not in JEI " + absent);
    }

    private void search(Minecraft mc) {
        var filter = Jei.runtime().getIngredientFilter();
        var actions = new ArrayList<Runnable>();
        actions.add(() -> mc.setScreen(new net.minecraft.client.gui.screens.inventory.InventoryScreen(mc.player)));
        for (String text : List.of("healing", "potion bucket", "splash water")) {
            actions.add(() -> filter.setFilterText(text));
            actions.add(() -> {
                var fluids = filter.getFilteredIngredients(NeoForgeTypes.FLUID_STACK);
                var items = filter.getFilteredIngredients(VanillaTypes.ITEM_STACK);
                Probe.log("search \"" + text + "\": " + items.size() + " items, " + fluids.size() + " fluids "
                        + fluids.stream().limit(12).map(Step::key).toList());
                Probe.shot("139-search-" + text.replace(' ', '_'));
            });
        }
        actions.add(() -> {
            var healing = potions().stream().filter(s -> key(s).startsWith("create:potion|minecraft:strong_healing")).findFirst();
            if (healing.isEmpty()) {
                Probe.log("no strong healing fluid");
                return;
            }
            var typed = Jei.runtime().getIngredientManager().createTypedIngredient(NeoForgeTypes.FLUID_STACK, healing.get()).orElseThrow();
            Jei.runtime().getRecipesGui().show(Jei.runtime().getJeiHelpers().getFocusFactory()
                    .createFocus(RecipeIngredientRole.OUTPUT, typed));
        });
        actions.add(() -> Probe.shot("139-strong-healing-recipe"));
        actions.add(() -> {
            filter.setFilterText("");
            mc.setScreen(null);
        });
        Probe.sequence(15, actions);
    }
}
