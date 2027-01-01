package uk.alexpitcher.atccompat;

public final class HeapHistogramTest {
    public static void main(String[] args) {
        HeapHistogram levels = new HeapHistogram(75, 90);
        check(levels.due(740, 1000) == 0, "below the first level");
        check(levels.due(750, 1000) == 75, "first level");
        check(levels.due(800, 1000) == 0, "first level only once");
        check(levels.due(950, 1000) == 90, "second level");
        check(levels.due(999, 1000) == 0, "nothing after the last level");
        check(new HeapHistogram(75, 90).due(990, 1000) == 90, "levels passed together count once");

        String list = HeapHistogram.take(10);
        check(list.contains("java.lang.String"), "names classes: " + list);
        check(list.lines().count() <= 13, "is cut: " + list);
        check(list.contains("Total"), "keeps the total: " + list);
    }

    private static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError(what);
        }
    }
}
