package uk.alexpitcher.atccompat;

import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;

public class MapSamplingBudgetTest {
    public static void main(String[] args) {
        MapSamplingBudget b = new MapSamplingBudget();
        Queue<String> q = new ArrayDeque<>(List.of("first", "forced", "third"));
        b.begin(0);
        if (!"first".equals(b.poll(q, 8_000_000))) throw new AssertionError("First sample must progress");
        if (b.poll(q, 8_000_001) != null || q.size() != 2) throw new AssertionError("Budget dropped work");
        if (b.drainDeferredTicks() != 1 || b.drainDeferredTicks() != 0) throw new AssertionError("Counter");
        b.begin(10_000_000);
        if (!"forced".equals(b.poll(q, 10_000_001))) throw new AssertionError("Queue lost order");
        if (!"third".equals(b.poll(q, 10_000_002))) throw new AssertionError("Budget blocked cheap work");
        if (b.poll(q, 15_000_000) != null || b.drainDeferredTicks() != 0) throw new AssertionError("False deferral");
    }
}
