package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.AdpotherEmissions;

/**
 * Pollution of the Realms patches the coke oven's old {@code tickRecipe}, which this TFMG no longer has, so coke ovens
 * made no pollution. The oven now uses up its coal in {@code manageRecipe}; report it there, as the old patch did.
 */
@Pseudo
@Mixin(targets = "com.drmangotea.tfmg.content.machinery.metallurgy.coke_oven.CokeOvenBlockEntity", remap = false)
public class TfmgCokeOvenPollutionMixin {
    @WrapOperation(method = "manageRecipe",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/world/item/ItemStack;shrink(I)V"))
    private void atccompat$reportBurnedFuel(ItemStack stack, int count, Operation<Void> original) {
        AdpotherEmissions.fuelBurned(stack, count, this);
        original.call(stack, count);
    }
}
