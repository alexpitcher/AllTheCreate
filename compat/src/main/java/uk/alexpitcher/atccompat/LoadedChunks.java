package uk.alexpitcher.atccompat;

import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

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

    /** The block there, or air while its chunk cannot be read right away. */
    public static BlockState blockOrAir(Level level, BlockPos pos) {
        return level.isClientSide || isReady(level, pos) ? level.getBlockState(pos) : Blocks.AIR.defaultBlockState();
    }

    public static boolean isReady(Level level, BlockPos pos) {
        return level.isLoaded(pos)
                && isReady(level, SectionPos.blockToSectionCoord(pos.getX()), SectionPos.blockToSectionCoord(pos.getZ()));
    }

    /** Whether every chunk between two corners can be read right away. */
    public static boolean isReady(Level level, BlockPos from, BlockPos to) {
        int minX = SectionPos.blockToSectionCoord(Math.min(from.getX(), to.getX()));
        int maxX = SectionPos.blockToSectionCoord(Math.max(from.getX(), to.getX()));
        int minZ = SectionPos.blockToSectionCoord(Math.min(from.getZ(), to.getZ()));
        int maxZ = SectionPos.blockToSectionCoord(Math.max(from.getZ(), to.getZ()));
        for (int x = minX; x <= maxX; x++) {
            for (int z = minZ; z <= maxZ; z++) {
                if (!isReady(level, x, z)) {
                    return false;
                }
            }
        }
        return true;
    }
}
