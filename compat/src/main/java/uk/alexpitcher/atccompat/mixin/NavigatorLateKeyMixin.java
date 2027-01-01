package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Create Railways Navigator registers its key once the client has started, after NeoForge has collected keys and read
 * the saved bindings. {@code NavigatorKeys} registers it in time, so the late call is skipped.
 */
@Pseudo
@Mixin(targets = "de.mrjulsen.crn.client.input.ModKeys", remap = false)
public class NavigatorLateKeyMixin {
    @Inject(method = "init", at = @At("HEAD"), cancellable = true)
    private static void atccompat$alreadyRegistered(CallbackInfo ci) {
        ci.cancel();
    }
}
