package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Queue;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.levelgen.Heightmap;
import org.slf4j.Logger;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Millénaire looks for a place for a village in new terrain. It read biomes up to 140 blocks away without asking whether
 * that terrain exists, and then took chunks that were still being generated for loaded ones, so the world stood still
 * for 26 seconds. The world generator can name a biome without the chunk. For the rest, the place waits its turn again,
 * which is what the mod does with a place whose chunks are not loaded.
 */
@Mixin(targets = "org.millenaire.world.VillageSpawnQueue", remap = false)
public abstract class VillageSpawnQueueMixin {
    @Shadow @Final
    private Queue<BlockPos> candidates;

    @Unique private static final Logger atccompat$LOGGER = LogUtils.getLogger();
    @Unique private static final long atccompat$RETRY_TICKS = 200;
    @Unique private final Map<BlockPos, Long> atccompat$deferred = new LinkedHashMap<>();
    @Unique private long atccompat$tick;
    @Unique private long atccompat$noiseCalls;
    @Unique private long atccompat$noiseNanos;

    // An unfinished candidate must not immediately re-enter the same hot queue. Use the
    // upstream lone-building queue's 200-tick backoff and keep candidates eligible for retry.
    @Unique
    private boolean atccompat$defer(BlockPos pos) {
        atccompat$deferred.putIfAbsent(new BlockPos(pos.getX(), 0, pos.getZ()),
                atccompat$tick + atccompat$RETRY_TICKS);
        return true;
    }

    @Inject(method = "trySpawnNext", at = @At("HEAD"))
    private void atccompat$retryCandidates(ServerLevel level, CallbackInfo ci) {
        atccompat$tick = level.getGameTime();
        // Insertion order is deadline order; do not scan the whole queue each tick.
        Iterator<Map.Entry<BlockPos, Long>> it = atccompat$deferred.entrySet().iterator();
        for (int n = 0; n < 5 && it.hasNext(); n++) {
            Map.Entry<BlockPos, Long> next = it.next();
            if (next.getValue() > atccompat$tick) break;
            candidates.add(next.getKey());
            it.remove();
        }
        if (atccompat$tick % 200 == 0 && (atccompat$noiseCalls != 0 || !atccompat$deferred.isEmpty())) {
            atccompat$LOGGER.info("ATC Millenaire: generator biome samples={}, total ms={}, deferred={}, main queue={}",
                    atccompat$noiseCalls, atccompat$noiseNanos / 1_000_000L, atccompat$deferred.size(), candidates.size());
            atccompat$noiseCalls = 0;
            atccompat$noiseNanos = 0;
        }
    }

    // Upstream ramps to five expensive attempts as the queue grows. During terrain
    // generation that feedback can monopolise the main thread. Start with one per queue.
    @Inject(method = "computeExpensiveBudget", at = @At("RETURN"), cancellable = true)
    private static void atccompat$capExpensiveWork(int queueSize, CallbackInfoReturnable<Integer> cir) {
        cir.setReturnValue(Math.min(cir.getReturnValue(), 1));
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Ljava/util/Queue;add(Ljava/lang/Object;)Z"))
    private boolean atccompat$deferUnreadyVillage(Queue<BlockPos> queue, Object pos) {
        return atccompat$defer((BlockPos) pos);
    }

    @Redirect(method = "processMainQueue", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getHeight(Lnet/minecraft/world/level/levelgen/Heightmap$Types;II)I"))
    private int atccompat$heightOfReadyChunk(ServerLevel level, Heightmap.Types type, int x, int z) {
        BlockPos pos = new BlockPos(x, 0, z);
        if (LoadedChunks.isReady(level, pos)) {
            return level.getHeight(type, x, z);
        }
        // The mod drops a place without ground, so it has to join the queue again.
        atccompat$defer(pos);
        return level.getMinBuildHeight();
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getBiome(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/core/Holder;"))
    private Holder<Biome> atccompat$biomeWithoutChunk(ServerLevel level, BlockPos pos) {
        // A biome is blended from its surroundings, so the neighbouring chunk may be read too.
        if (LoadedChunks.isReady(level, pos.offset(-4, 0, -4), pos.offset(4, 0, 4))) {
            return level.getBiome(pos);
        }
        long start = System.nanoTime();
        try {
            return level.getBiomeManager().withDifferentSource(level::getUncachedNoiseBiome).getBiome(pos);
        } finally {
            atccompat$noiseCalls++;
            atccompat$noiseNanos += System.nanoTime() - start;
        }
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;hasChunksAt(Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$chunksAreReady(ServerLevel level, BlockPos from, BlockPos to) {
        return LoadedChunks.isReady(level, from, to);
    }
}
