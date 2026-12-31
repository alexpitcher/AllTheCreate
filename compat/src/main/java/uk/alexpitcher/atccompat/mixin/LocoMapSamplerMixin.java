package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.Queue;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.MapSamplingBudget;

/** Loconautics samples up to 16 complete chunk maps, including synchronous disk work,
 * in a server tick. Keep the original maximum but stop between samples at 4 ms.
 * Never read game state off-thread or discard a queued forced refresh.
 */
@Mixin(targets = "com.lycoris.loconautics.content.schedule.map.ChunkColorSamplerHandler", remap = false)
public class LocoMapSamplerMixin {
    @Unique private final MapSamplingBudget atccompat$budget = new MapSamplingBudget();
    @Unique private int atccompat$ticks;

    @Inject(method = "onServerTick", at = @At("HEAD"))
    private void atccompat$begin(ServerTickEvent.Post event, CallbackInfo ci) {
        if (++atccompat$ticks == 200) {
            long count = atccompat$budget.drainDeferredTicks();
            if (count > 0) LogUtils.getLogger().info("ATC compat: Loconautics map work deferred on {}/200 ticks", count);
            atccompat$ticks = 0;
        }
        atccompat$budget.begin(System.nanoTime());
    }

    @Redirect(method = "onServerTick", at = @At(value = "INVOKE", target = "Ljava/util/Queue;poll()Ljava/lang/Object;"))
    private Object atccompat$poll(Queue<?> queue) {
        return atccompat$budget.poll(queue, System.nanoTime());
    }
}
