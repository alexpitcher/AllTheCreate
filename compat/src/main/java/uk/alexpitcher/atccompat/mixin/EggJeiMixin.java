package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Create Egg Production 1.1.0 describes its water with a class that newer Create versions no longer have, so its
 * whole JEI plugin failed and neither of its recipes was shown. AtcMixinPlugin replaces that class by EggWater in
 * these two. A mixin alone cannot, because its code could not name a class that is missing.
 */
@Mixin(targets = {
        "com.upo.createeggproduction.compat.jei.EggProductionCategory",
        "com.upo.createeggproduction.compat.jei.recipes.EggProductionRecipe"
}, remap = false)
public class EggJeiMixin {
}
