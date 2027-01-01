package uk.alexpitcher.atccompat.mixin;

import net.neoforged.neoforge.event.ItemAttributeModifierEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.QolConfig;

/**
 * Item attributes are collected while the game is still loading, and Create Quality of Life then read its server
 * config for its armour and reach bonuses, which is not there yet. That threw and abandoned the whole event. Until
 * the config has loaded the mod now adds no attributes, as before; afterwards it decides for itself.
 */
@Pseudo
@Mixin(targets = "fr.iglee42.createqualityoflife.utils.QOLConfigurableItem", remap = false)
public interface QolReachConfigMixin {
    @Inject(method = "modifyAttributes(Lnet/neoforged/neoforge/event/ItemAttributeModifierEvent;)V", at = @At("HEAD"), cancellable = true)
    private static void atccompat$waitForConfig(ItemAttributeModifierEvent event, CallbackInfo info) {
        if (!QolConfig.loaded()) {
            info.cancel();
        }
    }
}
