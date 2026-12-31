package uk.alexpitcher.atccompat.mixin;

import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Better Than Village looks for building sites and beacons around a village in loaded chunks only, but also took
 * chunks that were still generating. In a new world the server then stood still until each one was done. The mod
 * already skips a chunk that is not loaded, and looks again later. {@link VillageIsLoadedMixin} is the other half.
 */
@Mixin(targets = {
        "net.betterthanvillage.colony.Protection",
        "net.betterthanvillage.colony.SpawnSpots",
        "net.betterthanvillage.colony.StoragePlacer",
        "net.betterthanvillage.construction.SiteSearch",
        "net.betterthanvillage.construction.Terrain"}, remap = false)
public class VillageHasChunkMixin {
    @Redirect(method = "*", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;hasChunk(II)Z"))
    private static boolean atccompat$chunkIsReady(ServerLevel level, int x, int z) {
        return LoadedChunks.isReady(level, x, z);
    }
}
