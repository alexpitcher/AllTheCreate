package uk.alexpitcher.atccompat;

import java.util.HashMap;
import java.util.Map;

public class ColoringIndexSnapshotTest {
    private record Key(int block, int color) {
        @Override public int hashCode() { return 31 * block + color; }
    }
    public static void main(String[] args) {
        Map<Key, String> input = new HashMap<>();
        for (int block = 0; block < 2000; block++) {
            for (int color = 0; color < 16; color++) {
                input.put(new Key(block, color), block + ":" + color);
            }
        }
        Map<Key, String> expected = Map.copyOf(input);
        Map<Key, String> actual = ColoringIndexSnapshot.copy(input);
        if (!actual.equals(expected)) throw new AssertionError("Changed coloring table");
        input.clear();
        if (!actual.equals(expected)) throw new AssertionError("Snapshot was not detached");
        try {
            actual.clear();
            throw new AssertionError("Snapshot is mutable");
        } catch (UnsupportedOperationException expectedException) {}
        Map<Key, String> invalid = new HashMap<>();
        invalid.put(null, "value");
        rejectsNull(invalid);
        invalid.clear();
        invalid.put(new Key(1, 1), null);
        rejectsNull(invalid);
        System.out.println("Coloring index snapshot regression passed (" + actual.size() + " entries)");
    }
    private static void rejectsNull(Map<Key, String> input) {
        try {
            ColoringIndexSnapshot.copy(input);
            throw new AssertionError("Accepted null");
        } catch (NullPointerException expected) {}
    }
}
