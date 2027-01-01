package uk.alexpitcher.atccompat;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;
import java.util.function.Function;

/** Per-build identity set, preserving the first eligible item and the original order. */
public final class DistinctFacadeCandidates<T, K> {
    private final Set<K> seen = Collections.newSetFromMap(new IdentityHashMap<>());
    private int duplicates;

    public List<T> filter(Collection<T> input, Function<T, K> eligibleKey) {
        List<T> output = new ArrayList<>();
        for (T candidate : input) {
            K key = eligibleKey.apply(candidate);
            if (key == null) continue;
            if (seen.add(key)) output.add(candidate);
            else duplicates++;
        }
        return output;
    }

    public int distinct() { return seen.size(); }
    public int duplicates() { return duplicates; }
}
