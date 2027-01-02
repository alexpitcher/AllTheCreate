package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Create Nuclear's JEI plugin is a copy of Create's and registers Create's potion fluids a second time, with
 * Create's own interpreter. JEI rejects the second registration and logs two errors.
 */
@Pseudo
@Mixin(targets = "net.nuclearteam.createnuclear.compat.jei.CreateNuclearJEI", remap = false)
public class NuclearPotionSubtypeMixin {
    @Inject(method = "registerFluidSubtypes", at = @At("HEAD"), cancellable = true)
    private void atccompat$leaveToCreate(CallbackInfo ci) {
        ci.cancel();
    }
}
