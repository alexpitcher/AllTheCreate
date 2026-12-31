package uk.alexpitcher.atccompat;

import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;

/**
 * Minecraft calls a chunk loaded as soon as it has been asked for, even while it is still being generated. Reading a
 * block there makes the server wait until it is done. These checks only accept a chunk that can be read right away.
 */
public final class LoadedChunks {
    private LoadedChunks() {
    }

    public static boolean isReady(Level level, int chunkX, int chunkZ) {
        // Other threads and clients cannot ask this question, and a client never waits for a chunk.
        if (level instanceof ServerLevel server && server.getServer().isSameThread()) {
            return server.getChunkSource().getChunkNow(chunkX, chunkZ) != null;
        }
        return level.hasChunk(chunkX, chunkZ);
    }

    public static boolean isReady(Level level, BlockPos pos) {
        return level.isLoaded(pos)
                && isReady(level, SectionPos.blockToSectionCoord(pos.getX()), SectionPos.blockToSectionCoord(pos.getZ()));
    }
}
