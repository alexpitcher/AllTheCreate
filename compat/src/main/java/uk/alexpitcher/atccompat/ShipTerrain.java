package uk.alexpitcher.atccompat;

import com.mojang.logging.LogUtils;
import java.util.HashMap;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;

/** Whether ships must stand still because terrain around one of them is not generated yet. Only for the server thread. */
public final class ShipTerrain {
    private static final TicketType<ChunkPos> TICKET =
            TicketType.create("atccompat_ship", (a, b) -> Long.compare(a.toLong(), b.toLong()), 100);
    /** After this the mod may wait in its own way, so that a chunk that never comes cannot hold all ships forever. */
    private static final long LONGEST = 180;
    private static final int[][] WITH_NEIGHBOURS = {{0, 0}, {-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    /** Since when each dimension waits, in seconds */
    private static final Map<ResourceKey<Level>, Long> SINCE = new HashMap<>();
    private static ResourceKey<Level> dimension;
    /** Ships pushed during a wait, and in which tick for the first time */
    private static final Map<Object, Long> PUSHED = new WeakHashMap<>();
    private static boolean missing;
    private static long reported;

    private ShipTerrain() {
    }

    public static void startTick(ServerLevel level) {
        dimension = level.dimension();
        missing = false;
    }

    /** Without missing terrain in this tick. The physics may move ships only then. */
    public static boolean isComplete() {
        if (!missing) {
            SINCE.remove(dimension);
            if (SINCE.isEmpty()) {
                PUSHED.clear();
            }
        }
        return !missing;
    }

    /** Asks for the chunk and those beside it, as the physics looks one block over the edge. */
    public static boolean isReady(ServerLevel level, int chunkX, int chunkZ) {
        boolean ready = true;
        for (int[] side : WITH_NEIGHBOURS) {
            int x = chunkX + side[0], z = chunkZ + side[1];
            if (!LoadedChunks.isReady(level, x, z)) {
                ChunkPos pos = new ChunkPos(x, z);
                level.getChunkSource().addRegionTicket(TICKET, pos, 0, pos);
                ready = false;
            }
        }
        if (ready) {
            return true;
        }
        long now = System.nanoTime() / 1_000_000_000;
        if (now - SINCE.computeIfAbsent(level.dimension(), key -> now) > LONGEST) {
            return true;
        }
        if (reported == 0 || now - reported >= 60) {
            reported = now;
            LogUtils.getLogger().info("ATC compat: holding ships in {} until the terrain around them is generated", level.dimension().location());
        }
        missing = true;
        return false;
    }

    /**
     * Something that pushes a ship in every tick would build up speed for as long as the ship is held, and shoot it
     * off afterwards. So only the first tick counts, which a new ship also needs to get its speed.
     */
    public static boolean mayPush(ServerLevel level, Object ship) {
        if (SINCE.isEmpty() || !level.getServer().isSameThread() || !SINCE.containsKey(level.dimension())) {
            return true;
        }
        return PUSHED.computeIfAbsent(ship, key -> level.getGameTime()) == level.getGameTime();
    }
}
