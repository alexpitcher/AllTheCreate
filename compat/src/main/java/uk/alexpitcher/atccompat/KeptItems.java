package uk.alexpitcher.atccompat;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Predicate;

/** Searches a list that no longer changes once, and afterwards goes through what it found, in the same order. */
public final class KeptItems<T> {
    private volatile List<T> kept;

    public void forEach(Iterable<T> all, Predicate<? super T> keep, Consumer<? super T> action) {
        List<T> found = kept;
        if (found == null) {
            found = new ArrayList<>();
            for (T item : all) {
                if (keep.test(item)) {
                    found.add(item);
                }
            }
            // Nothing found may mean that it was asked too early, so look again next time.
            if (!found.isEmpty()) {
                kept = List.copyOf(found);
            }
        }
        found.forEach(action);
    }
}
