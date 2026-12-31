package uk.alexpitcher.atccompat;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

/** A read-only detached snapshot using HashMap instead of MapN's linear probing. */
public final class ColoringIndexSnapshot {
    private ColoringIndexSnapshot() {}

    public static <K, V> Map<K, V> copy(Map<K, V> source) {
        // Preserve Map.copyOf's null rejection and snapshot semantics.
        Map<K, V> copy = new HashMap<>(source);
        copy.forEach((key, value) -> { Objects.requireNonNull(key); Objects.requireNonNull(value); });
        return Collections.unmodifiableMap(copy);
    }
}
