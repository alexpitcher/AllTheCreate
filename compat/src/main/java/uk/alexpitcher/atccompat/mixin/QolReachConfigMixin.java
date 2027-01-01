package uk.alexpitcher.atccompat.mixin;

import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.QolConfig;

/**
 * Item attributes are collected while the game is still loading, and Create Quality of Life then read its server
 * config, which is not there yet. That threw and abandoned the whole event. Until the config has loaded there is now
 * no extra reach; afterwards the mod decides as before.
 */
@Pseudo
@Mixin(targets = "fr.iglee42.createqualityoflife.utils.QOLConfigurableItem", remap = false)
public interface QolReachConfigMixin {
    @Inject(method = "appliesReach(Lnet/minecraft/world/item/ItemStack;)Z", at = @At("HEAD"), cancellable = true)
    private void atccompat$waitForConfig(ItemStack stack, CallbackInfoReturnable<Boolean> result) {
        if (!QolConfig.loaded()) {
            result.setReturnValue(false);
        }
    }
}
