package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.levelgen.Heightmap;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Millénaire looks for a place for a village in new terrain. It read biomes up to 140 blocks away without asking whether
 * that terrain exists, and then took chunks that were still being generated for loaded ones, so the world stood still
 * for 26 seconds. The world generator can name a biome without the chunk. For the rest, the place waits its turn again,
 * which is what the mod does with a place whose chunks are not loaded.
 */
@Mixin(targets = "org.millenaire.world.VillageSpawnQueue", remap = false)
public abstract class VillageSpawnQueueMixin {
    @Shadow
    public abstract void enqueue(BlockPos pos);

    @Redirect(method = "processMainQueue", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getHeight(Lnet/minecraft/world/level/levelgen/Heightmap$Types;II)I"))
    private int atccompat$heightOfReadyChunk(ServerLevel level, Heightmap.Types type, int x, int z) {
        BlockPos pos = new BlockPos(x, 0, z);
        if (LoadedChunks.isReady(level, pos)) {
            return level.getHeight(type, x, z);
        }
        // The mod drops a place without ground, so it has to join the queue again.
        enqueue(pos);
        return level.getMinBuildHeight();
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getBiome(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/core/Holder;"))
    private static Holder<Biome> atccompat$biomeWithoutChunk(ServerLevel level, BlockPos pos) {
        // A biome is blended from its surroundings, so the neighbouring chunk may be read too.
        if (LoadedChunks.isReady(level, pos.offset(-4, 0, -4), pos.offset(4, 0, 4))) {
            return level.getBiome(pos);
        }
        return level.getBiomeManager().withDifferentSource(level::getUncachedNoiseBiome).getBiome(pos);
    }

    @Redirect(method = "trySpawnVillage", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;hasChunksAt(Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$chunksAreReady(ServerLevel level, BlockPos from, BlockPos to) {
        return LoadedChunks.isReady(level, from, to);
    }
}
