package uk.alexpitcher.atccompat.mixin;

import net.minecraft.world.item.crafting.RecipeHolder;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;

/**
 * Create Ratatouille and its Fried Delights add-on declare their JEI pages for plain recipes but hand JEI the holders
 * around them, which Create's categories need. JEI 19.76 checks that, which ended both plugins' recipe registration at
 * the first page, so neither mod showed any processing recipe. The pages are declared for holders instead.
 */
@Pseudo
@Mixin(targets = {
        "org.forsteri.ratatouille.compat.jei.RatatouilleJei$CategoryBuilder",
        "org.starfruit.ratatouillefrieddelights.compat.jei.RFDJei$CategoryBuilder"
}, remap = false)
public class RatatouilleJeiMixin {
    @ModifyArg(method = "build", at = @At(value = "INVOKE",
            target = "Lmezz/jei/api/recipe/RecipeType;<init>(Lnet/minecraft/resources/ResourceLocation;Ljava/lang/Class;)V"), index = 1)
    private Class<?> atccompat$holders(Class<?> recipe) {
        return RecipeHolder.class;
    }
}
