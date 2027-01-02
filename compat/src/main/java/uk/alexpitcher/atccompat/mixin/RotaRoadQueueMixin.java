package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.mojang.logging.LogUtils;
import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.RoadWorkQueue;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;

/** Rota Roads 2.6.0 submits a cell every 40 ticks until its single graph worker starts it. */
@Mixin(targets = "com.rotaroads.event.StructureEventListener", remap = false)
public abstract class RotaRoadQueueMixin {
    @Unique private static final RoadWorkQueue atccompat$pending = new RoadWorkQueue();
    @Unique private static final AtomicBoolean atccompat$reported = new AtomicBoolean();

    // The first submit in this exact pinned method is the regional cell task; the second is a
    // different prospecting task and is intentionally untouched. Both Future results are discarded.
    @WrapOperation(method = "onPlayerTick(Lnet/neoforged/neoforge/event/tick/PlayerTickEvent$Post;)V",
            at = @At(value = "INVOKE", target = "Ljava/util/concurrent/ExecutorService;submit(Ljava/lang/Runnable;)Ljava/util/concurrent/Future;", ordinal = 0))
    private static Future<?> atccompat$deduplicate(ExecutorService executor, Runnable task, Operation<Future<?>> original,
                                                   @Local(name = "serverLevel") ServerLevel level,
                                                   @Local(name = "cx") int cx, @Local(name = "cz") int cz) {
        return atccompat$pending.submit(level, cx, cz, task, wrapped -> original.call(executor, wrapped), () -> {
            if (atccompat$reported.compareAndSet(false, true)) {
                LogUtils.getLogger().info("ATC compat: coalesced duplicate queued Rota Roads cell");
            }
        });
    }
}
