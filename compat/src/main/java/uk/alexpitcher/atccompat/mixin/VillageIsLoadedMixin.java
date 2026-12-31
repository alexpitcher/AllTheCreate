package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/** See {@link VillageHasChunkMixin}. These are the classes that the village's catch-up work goes through. */
@Mixin(targets = {
        "net.betterthanvillage.colony.ColonyStorage",
        "net.betterthanvillage.colony.Protection",
        "net.betterthanvillage.colony.StoragePlacer",
        "net.betterthanvillage.construction.CatchupConstruction",
        "net.betterthanvillage.construction.Roads",
        "net.betterthanvillage.society.OfflineSim"}, remap = false)
public class VillageIsLoadedMixin {
    @Redirect(method = "*", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;isLoaded(Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$chunkIsReady(ServerLevel level, BlockPos pos) {
        return LoadedChunks.isReady(level, pos);
    }
}
