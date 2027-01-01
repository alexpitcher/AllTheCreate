package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Before a pipe looks for what it is connected to, Create checks that the chunk next to it is there, and otherwise
 * tries again later. A chunk that is still generating passed that check, and reading a tank or item vault there made
 * the server wait. It now counts as absent. An item vault reads its controller, up to 9 blocks away, so the chunks that
 * far have to be ready too.
 */
@Mixin(targets = "com.simibubi.create.content.fluids.PipeConnection", remap = false)
public class PipeSourceReadyMixin {
    private static final int REACH = 10;

    @Redirect(method = "determineSource", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/Level;getChunk(IILnet/minecraft/world/level/chunk/status/ChunkStatus;Z)Lnet/minecraft/world/level/chunk/ChunkAccess;"))
    private ChunkAccess atccompat$onlyReadyNeighbours(Level level, int x, int z, ChunkStatus status, boolean require,
            Level world, BlockPos pipe) {
        if (!level.isClientSide && !LoadedChunks.isReady(level, pipe.offset(-REACH, 0, -REACH), pipe.offset(REACH, 0, REACH))) {
            return null;
        }
        return level.getChunk(x, z, status, require);
    }
}
