package uk.alexpitcher.atccompat;

public final class HeapHistogramTest {
    public static void main(String[] args) {
        HeapHistogram levels = levels();
        check(levels.due(840, 1000, 300, 1000) == 0, "below the first level");
        check(levels.due(990, 1000, 40, 1000) == 0, "a full heap that collects quickly is only garbage");
        check(levels.due(860, 1000, 200, 1000) == 85, "first level");
        check(levels.due(900, 1000, 300, 1000) == 0, "first level only once");
        check(levels.due(960, 1000, 800, 1000) == 95, "second level");
        check(levels.due(999, 1000, 900, 1000) == 0, "nothing after the last level");
        check(levels().due(990, 1000, 900, 1000) == 95, "levels passed together count once");

        String list = HeapHistogram.take(10);
        check(list.contains("java.lang.String"), "names classes: " + list);
        check(list.lines().count() <= 13, "is cut: " + list);
        check(list.contains("Total"), "keeps the total: " + list);
    }

    private static HeapHistogram levels() {
        return new HeapHistogram(new HeapHistogram.Level(85, 20), new HeapHistogram.Level(95, 50));
    }

    private static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError(what);
        }
    }
}
