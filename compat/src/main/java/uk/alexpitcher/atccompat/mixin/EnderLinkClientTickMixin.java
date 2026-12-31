package uk.alexpitcher.atccompat.mixin;

import net.minecraft.client.Minecraft;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Create: Ender Link 1.4.1 builds an item stack of its own on the first client tick. A tick that runs while the
 * game is still loading comes before the item is registered, and the client crashes at startup. There is nothing
 * to draw without a world, so the tick waits for one.
 */
@Mixin(targets = "io.github.cotrin8672.cel.CreateEnderLinkClient", remap = false)
public class EnderLinkClientTickMixin {
    @Inject(method = {"onTickPre", "onTickPost"}, at = @At("HEAD"), cancellable = true)
    private void atccompat$onlyInAWorld(CallbackInfo ci) {
        if (Minecraft.getInstance().level == null) {
            ci.cancel();
        }
    }
}
