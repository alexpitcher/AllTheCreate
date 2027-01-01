package uk.alexpitcher.atccompat;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class SpawnBacklogTest {
    public static void main(String[] args) {
        SpawnBacklog<Integer, Long, String> backlog = new SpawnBacklog<>(200, 2, 3, 2);
        Object world = new Object();
        List<Integer> back = new ArrayList<>();
        backlog.enter(world);
        backlog.defer(1, 0);
        backlog.defer(1, 150);
        backlog.defer(2, 0);
        backlog.defer(3, 10);
        require(backlog.waiting() == 3, "a place waits only once");
        backlog.release(199, back::add);
        require(back.isEmpty(), "nothing returns before its wait is over");
        backlog.release(210, back::add);
        require(back.equals(List.of(1, 2)), "oldest first, and only a few in one tick");
        backlog.release(210, back::add);
        require(back.equals(List.of(1, 2, 3)) && backlog.waiting() == 0, "every place returns in the end");

        for (int place = 10; place < 14; place++) {
            backlog.defer(place, 0);
        }
        back.clear();
        backlog.release(1000, back::add);
        require(back.equals(List.of(11, 12)) && backlog.dropped() == 1, "the list is bounded");

        AtomicInteger named = new AtomicInteger();
        for (int i = 0; i < 100; i++) {
            backlog.biome(7L, () -> "plains" + named.incrementAndGet());
        }
        require(named.get() == 1, "a spot is named once");
        backlog.biome(8L, () -> "forest");
        backlog.biome(9L, () -> "river");
        backlog.biome(7L, () -> "plains" + named.incrementAndGet());
        require(named.get() == 2, "the names are bounded");

        backlog.enter(world);
        require(backlog.waiting() == 1, "the same world keeps its places");
        backlog.enter(new Object());
        require(backlog.waiting() == 0 && backlog.dropped() == 0, "places do not cross worlds");
        require(backlog.biome(9L, () -> "desert").equals("desert"), "names do not cross worlds");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
