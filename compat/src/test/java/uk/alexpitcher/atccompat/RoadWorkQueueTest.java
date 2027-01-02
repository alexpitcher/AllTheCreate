package uk.alexpitcher.atccompat;

import java.util.ArrayDeque;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.concurrent.Future;

public final class RoadWorkQueueTest {
    public static void main(String[] args) {
        RoadWorkQueue work = new RoadWorkQueue();
        ArrayDeque<Runnable> queued = new ArrayDeque<>();
        AtomicInteger ran = new AtomicInteger(), skipped = new AtomicInteger();
        Object a = new Object(), b = new Object();
        Function<Runnable, Future<?>> save = task -> {
            queued.add(task);
            return new CompletableFuture<>();
        };
        for (int i = 0; i < 1000; i++) {
            work.submit(a, -3, 9, ran::incrementAndGet, save, skipped::incrementAndGet);
        }
        require(queued.size() == 1 && skipped.get() == 999, "one pending task per cell");
        work.submit(a, -3, 10, ran::incrementAndGet, save, skipped::incrementAndGet);
        work.submit(b, -3, 9, ran::incrementAndGet, save, skipped::incrementAndGet);
        require(queued.size() == 3, "distinct cells and worlds never coalesce");
        while (!queued.isEmpty()) queued.remove().run();
        require(ran.get() == 3, "all unique tasks executed");
        work.submit(a, -3, 9, () -> { throw new IllegalStateException(); }, save, skipped::incrementAndGet);
        try { queued.remove().run(); } catch (IllegalStateException expected) {}
        work.submit(a, -3, 9, ran::incrementAndGet, save, skipped::incrementAndGet);
        require(queued.size() == 1, "work released after failure");
        queued.remove().run();
        try {
            work.submit(a, -3, 9, ran::incrementAndGet, task -> { throw new RejectedExecutionException(); }, skipped::incrementAndGet);
        } catch (RejectedExecutionException expected) {}
        work.submit(a, -3, 9, ran::incrementAndGet, save, skipped::incrementAndGet);
        require(queued.size() == 1, "work released after rejection");
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
