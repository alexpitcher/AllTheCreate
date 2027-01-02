package uk.alexpitcher.atccompat;

import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.UUID;
import java.util.WeakHashMap;
import java.util.function.BiFunction;
import java.util.function.Consumer;

import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.level.ChunkPos;

/**
 * Helps Autonomous Colonies found its first colony. The mod picks spots 384 to 768 blocks from a player and rejects
 * every one whose chunk is not loaded, which at normal view distances is all of them. This loads one rejected spot at
 * a time in the background, and lets the mod judge the same spot again once it can be read.
 *
 * <p>MineColonies then claims the 9 by 9 chunks around the town hall in a single tick, and waits for each one that has
 * not been generated. That froze the world for almost a minute. So a good spot is held back until all of them are there.
 *
 * <p>Only until the first colony stands. The mod has no limit of its own: with its spots loaded it would found a new
 * colony for every player every five minutes.
 */
public final class StartingColony {
    /** Expires by itself, so a spot nobody asks about again does not stay loaded. */
    private static final TicketType<ChunkPos> TICKET =
            TicketType.create("atccompat_starting_colony", (a, b) -> Long.compare(a.toLong(), b.toLong()), 1200);
    /** As many as the mod tries in one round. */
    private static final int SPOTS_PER_ROUND = 12;
    private static final int ROUND_TICKS = 6000;
    /** How far MineColonies claims around a new town hall, in chunks (initialColonySize). */
    private static final int CLAIM = 4;

    private static final Map<ServerLevel, Search> SEARCHES = new WeakHashMap<>();
    private static BlockPos rejected;

    private static final class Search {
        Spot waiting;
        long roundStart = Long.MIN_VALUE / 2;
        int spots;
    }

    private record Spot(UUID player, BlockPos origin, double angle, int distance, ChunkPos chunk, int radius) {
    }

    private StartingColony() {
    }

    /** Stands in for the mod's own check, which also accepts chunks that are still generating. */
    public static boolean canRead(ServerLevel level, BlockPos pos) {
        boolean ready = LoadedChunks.isReady(level, pos);
        rejected = ready ? null : pos.immutable();
        return ready;
    }

    /** Runs the mod's search for a spot, first with the one that was loaded for it. */
    public static BlockPos find(ServerLevel level, ServerPlayer player, BlockPos origin, Random random,
            BiFunction<BlockPos, Random, BlockPos> original) {
        Search search = SEARCHES.computeIfAbsent(level, key -> new Search());
        if (player == null || hasColony(level)) {
            search.waiting = null;
            BlockPos found = original.apply(origin, random);
            return found != null && isReady(level, new ChunkPos(found), CLAIM) ? found : null;
        }
        Spot spot = search.waiting;
        boolean loaded = spot != null && isReady(level, spot.chunk, spot.radius);
        BlockPos from = loaded ? spot.origin : origin.immutable();
        Draw draw = loaded ? new Draw(spot.angle, spot.distance) : new Draw(random);
        rejected = null;
        BlockPos found = original.apply(from, draw);
        if (loaded) {
            search.waiting = null;
        }
        if (found != null) {
            ChunkPos chunk = new ChunkPos(found);
            if (isReady(level, chunk, CLAIM)) {
                return found;
            }
            if (search.waiting == null) {
                await(level, search, new Spot(player.getUUID(), from, draw.angle, draw.distance, chunk, CLAIM));
            }
            return null;
        }
        long now = level.getGameTime();
        if (now - search.roundStart >= ROUND_TICKS) {
            search.roundStart = now;
            search.spots = 0;
        }
        if (search.waiting == null && rejected != null && search.spots < SPOTS_PER_ROUND) {
            search.spots++;
            await(level, search, new Spot(player.getUUID(), from, draw.angle, draw.distance, new ChunkPos(rejected), 0));
        }
        return null;
    }

    private static void await(ServerLevel level, Search search, Spot spot) {
        search.waiting = spot;
        level.getChunkSource().addRegionTicket(TICKET, spot.chunk, spot.radius, spot.chunk);
    }

    /** Lets the mod search again as soon as the spot it waits for can be read. */
    public static void tick(MinecraftServer server, Consumer<ServerPlayer> search) {
        if (server.getTickCount() % 20 != 0) {
            return;
        }
        for (ServerLevel level : List.copyOf(SEARCHES.keySet())) {
            Search state = SEARCHES.get(level);
            Spot spot = state == null ? null : state.waiting;
            if (spot == null || level.getServer() != server) {
                continue;
            }
            ServerPlayer player = server.getPlayerList().getPlayer(spot.player);
            if (player == null || player.serverLevel() != level) {
                state.waiting = null;
            } else if (isReady(level, spot.chunk, spot.radius)) {
                search.accept(player);
            } else {
                await(level, state, spot);
            }
        }
    }

    private static boolean isReady(ServerLevel level, ChunkPos chunk, int radius) {
        for (int x = -radius; x <= radius; x++) {
            for (int z = -radius; z <= radius; z++) {
                if (!LoadedChunks.isReady(level, chunk.x + x, chunk.z + z)) {
                    return false;
                }
            }
        }
        return true;
    }

    private static boolean hasColony(ServerLevel level) {
        try {
            Class<?> type = Class.forName("com.shadow.autonomouscolonies.AutonomousColonyWorldData");
            Object data = type.getMethod("get", ServerLevel.class).invoke(null, level);
            Object profiles = type.getMethod("getProfiles", net.minecraft.resources.ResourceLocation.class)
                    .invoke(data, level.dimension().location());
            return !((List<?>) profiles).isEmpty();
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Autonomous Colonies keeps its colonies elsewhere now", e);
        }
    }

    /** Remembers the angle and distance that the mod draws, or repeats an earlier draw. */
    private static final class Draw extends Random {
        private final transient Random source;
        private double angle;
        private int distance;

        Draw(Random source) {
            this.source = source;
        }

        Draw(double angle, int distance) {
            this.source = null;
            this.angle = angle;
            this.distance = distance;
        }

        @Override
        public double nextDouble() {
            return source == null ? angle : (angle = source.nextDouble());
        }

        @Override
        public int nextInt(int bound) {
            return source == null ? distance : (distance = source.nextInt(bound));
        }
    }
}
