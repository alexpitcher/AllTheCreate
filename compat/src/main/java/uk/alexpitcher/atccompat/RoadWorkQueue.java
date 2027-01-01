package uk.alexpitcher.atccompat;

import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Future;
import java.util.function.Function;

/** Deduplicate only queued/in-flight work. Completed cells remain Rota's responsibility. */
public final class RoadWorkQueue {
    private record Cell(Object level, int x, int z) {}
    private final Set<Cell> pending = ConcurrentHashMap.newKeySet();

    public Future<?> submit(Object level, int x, int z, Runnable task,
                            Function<Runnable, Future<?>> submitter, Runnable duplicate) {
        Cell cell = new Cell(level, x, z);
        if (!pending.add(cell)) {
            duplicate.run();
            return CompletableFuture.completedFuture(null);
        }
        try {
            return submitter.apply(() -> {
                try {
                    task.run();
                } finally {
                    pending.remove(cell);
                }
            });
        } catch (RuntimeException | Error failure) {
            pending.remove(cell);
            throw failure;
        }
    }
}
