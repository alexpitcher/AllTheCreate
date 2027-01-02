package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Recipe Essentials hashes an item type's default components each time a stack of it is made, to compare stacks
 * faster. The components are shared by all those stacks and do not change, so the hash is now kept with them.
 */
@Mixin(targets = "net.minecraft.core.component.DataComponentMap$Builder$SimpleMap")
public abstract class ComponentHashMixin {
    @Unique
    private int atccompat$hash; // 0 until known. Two threads may both work it out, and get the same.

    @Inject(method = "hashCode()I", at = @At("HEAD"), cancellable = true)
    private void atccompat$known(CallbackInfoReturnable<Integer> result) {
        if (atccompat$hash != 0) {
            result.setReturnValue(atccompat$hash);
        }
    }

    @Inject(method = "hashCode()I", at = @At("RETURN"))
    private void atccompat$keep(CallbackInfoReturnable<Integer> result) {
        atccompat$hash = result.getReturnValueI();
    }
}
