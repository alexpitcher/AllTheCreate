package uk.alexpitcher.atccompat.mixin;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * NTGL 3.2.0 goes through two plain hash maps on every client tick. When a gun's renderer adds itself during that
 * moment, the client crashes with a ConcurrentModificationException. These maps allow both at once.
 */
@Mixin(targets = "com.nukateam.ntgl.client.handlers.ClientTickHandler", remap = false)
public class NtglClientTickMixin {
    @Shadow @Final @Mutable
    private static Map<?, ?> tickingAnimators;

    @Shadow @Final @Mutable
    private static Map<?, ?> tickers;

    @Inject(method = "<clinit>", at = @At("TAIL"))
    private static void atccompat$allowAddingDuringATick(CallbackInfo ci) {
        tickingAnimators = new ConcurrentHashMap<>();
        tickers = new ConcurrentHashMap<>();
    }
}
