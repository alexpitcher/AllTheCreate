package uk.alexpitcher.atccompat.mixin;

import java.util.concurrent.atomic.AtomicBoolean;

import com.mojang.logging.LogUtils;
import net.minecraft.server.level.WorldGenRegion;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * A caller that passes {@code requireChunk = false} accepts "no chunk", but the world generation
 * region throws anyway. Rota Roads reaches this through a biome lookup outside the region, and
 * each throw builds a full crash report, stalling the server. Returning null lets the biome
 * lookup fall back to the world's biome source, which gives the same biome without the chunk.
 */
@Mixin(WorldGenRegion.class)
public class WorldGenRegionMixin {
    @Unique
    private static final AtomicBoolean ATCCOMPAT$REPORTED = new AtomicBoolean();

    @Inject(
            method = "getChunk(IILnet/minecraft/world/level/chunk/status/ChunkStatus;Z)Lnet/minecraft/world/level/chunk/ChunkAccess;",
            at = @At(value = "INVOKE",
                    target = "Lnet/minecraft/CrashReport;forThrowable(Ljava/lang/Throwable;Ljava/lang/String;)Lnet/minecraft/CrashReport;"),
            cancellable = true)
    private void atccompat$optionalChunk(int x, int z, ChunkStatus status, boolean requireChunk,
            CallbackInfoReturnable<ChunkAccess> callback) {
        if (!requireChunk) {
            if (ATCCOMPAT$REPORTED.compareAndSet(false, true)) {
                LogUtils.getLogger().warn("ATC compat: answered an optional out-of-region chunk lookup", new Throwable());
            }
            callback.setReturnValue(null);
        }
    }
}
