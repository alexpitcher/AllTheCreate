package uk.alexpitcher.atccompat.mixin;

import net.neoforged.fml.event.config.ModConfigEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Better Advancements casts the reloaded config to a file config to load it again. NeoForge hands it a plain one,
 * having already read the file, so the handler threw and the edited settings were never applied.
 */
@Pseudo
@Mixin(targets = "betteradvancements.neoforge.config.Config", remap = false)
public class BetterAdvancementsReloadMixin {

    @Inject(method = "onFileChange", at = @At("HEAD"), cancellable = true)
    private void atccompat$applyReload(ModConfigEvent.Reloading event, CallbackInfo ci) throws ReflectiveOperationException {
        if (event.getConfig().getModId().equals("betteradvancements")) {
            Class.forName("betteradvancements.neoforge.config.ConfigValues").getMethod("pushChanges").invoke(null);
        }
        ci.cancel();
    }
}
