package uk.alexpitcher.atccompat;

import java.util.Queue;

/** Cooperative per-tick budget: one job always progresses, more only if time remains. */
public final class MapSamplingBudget {
    private static final long BUDGET_NS = 4_000_000L;
    private long started;
    private int processed;
    private long deferredTicks;

    public void begin(long now) {
        started = now;
        processed = 0;
    }

    public <T> T poll(Queue<T> queue, long now) {
        if (processed > 0 && now - started >= BUDGET_NS && queue.peek() != null) {
            deferredTicks++;
            return null; // Leave queued work (including forced refreshes) untouched.
        }
        T item = queue.poll();
        if (item != null) processed++;
        return item;
    }

    public long drainDeferredTicks() {
        long count = deferredTicks;
        deferredTicks = 0;
        return count;
    }
}
