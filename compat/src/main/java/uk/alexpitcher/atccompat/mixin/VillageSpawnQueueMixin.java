package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.Queue;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.levelgen.Heightmap;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.LoadedChunks;
import uk.alexpitcher.atccompat.SpawnBacklog;

/**
 * Millénaire 9.0.0-dev-preview.8 looks for a place for a village in new terrain. It read biomes up to 140 blocks away,
 * which waits for any chunk that is still being generated, and then took such chunks for loaded ones. A biome is now
 * read from a chunk only when that chunk is ready. Otherwise the world generator names it, once per spot. A place
 * whose chunks are not ready waits ten seconds before it is tried again, and no block is read there before then.
 */
@Mixin(targets = "org.millenaire.world.VillageSpawnQueue", remap = false)
public abstract class VillageSpawnQueueMixin {
    /** A biome is blended from its surroundings, and the search for structures reaches 3 blocks past a village. */
    @Unique private static final int MARGIN = 4;

    @Shadow @Final
    private Queue<BlockPos> candidates;

    @Unique private final SpawnBacklog<BlockPos, Long, Holder<Biome>> atccompat$backlog = new SpawnBacklog<>(200, 5, 4096, 65536);
    @Unique private long atccompat$tick;

    @Inject(method = "trySpawnNext", at = @At("HEAD"))
    private void atccompat$retry(ServerLevel level, CallbackInfo ci) {
        atccompat$tick = level.getGameTime();
        atccompat$backlog.enter(level);
        atccompat$backlog.release(atccompat$tick, candidates::add);
        if (atccompat$tick % 1200 == 0 && atccompat$backlog.waiting() != 0) {
            LogUtils.getLogger().info("ATC compat: Millénaire places waiting for terrain: {}, given up: {}",
                    atccompat$backlog.waiting(), atccompat$backlog.dropped());
        }
    }

    /** The mod tries up to five places in a tick as its queue grows, which is more work than a tick has room for. */
    @Inject(method = "computeExpensiveBudget", at = @At("RETURN"), cancellable = true)
    private static void atccompat$onePlaceAtATime(int queueSize, CallbackInfoReturnable<Integer> cir) {
        cir.setReturnValue(Math.min(cir.getReturnValue(), 1));
    }

    @Redirect(method = "processMainQueue", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getHeight(Lnet/minecraft/world/level/levelgen/Heightmap$Types;II)I"))
    private int atccompat$heightOfReadyChunk(ServerLevel level, Heightmap.Types type, int x, int z) {
        BlockPos pos = new BlockPos(x, 0, z);
        if (LoadedChunks.isReady(level, pos.offset(-MARGIN, 0, -MARGIN), pos.offset(MARGIN, 0, MARGIN))) {
            return level.getHeight(type, x, z);
        }
        // The mod drops a place without ground, so it has to join the queue again later.
        atccompat$backlog.defer(pos, atccompat$tick);
        return level.getMinBuildHeight();
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getBiome(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/core/Holder;"))
    private Holder<Biome> atccompat$biomeWithoutWaiting(ServerLevel level, BlockPos pos) {
        if (LoadedChunks.isReady(level, pos.offset(-MARGIN, 0, -MARGIN), pos.offset(MARGIN, 0, MARGIN))) {
            return level.getBiome(pos);
        }
        return level.getBiomeManager().withDifferentSource((x, y, z) -> atccompat$backlog.biome(
                BlockPos.asLong(x, y, z), () -> level.getUncachedNoiseBiome(x, y, z))).getBiome(pos);
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;hasChunksAt(Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/BlockPos;)Z"))
    private boolean atccompat$chunksAreReady(ServerLevel level, BlockPos from, BlockPos to) {
        return LoadedChunks.isReady(level, from.offset(-MARGIN, 0, -MARGIN), to.offset(MARGIN, 0, MARGIN));
    }

    /** The mod puts a village whose chunks are missing straight back in the queue, to be tried again on the next tick. */
    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Ljava/util/Queue;add(Ljava/lang/Object;)Z"))
    private boolean atccompat$waitForTerrain(Queue<BlockPos> queue, Object pos) {
        atccompat$backlog.defer((BlockPos) pos, atccompat$tick);
        return true;
    }
}
