package uk.alexpitcher.atccompat;

import java.lang.ref.WeakReference;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.Supplier;

/**
 * Places that wait for their terrain, and the biomes already named for terrain that does not exist yet.
 * Both are bounded and belong to one world only.
 */
public final class SpawnBacklog<P, K, B> {
    private final long delay;
    private final int perTick;
    private final int capacity;
    private final Map<P, Long> waiting = new LinkedHashMap<>();
    private final Map<K, B> biomes;
    private WeakReference<Object> world = new WeakReference<>(null);
    private long dropped;

    public SpawnBacklog(long delay, int perTick, int capacity, int biomeCapacity) {
        this.delay = delay;
        this.perTick = perTick;
        this.capacity = capacity;
        this.biomes = new LinkedHashMap<>(256, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, B> eldest) {
                return size() > biomeCapacity;
            }
        };
    }

    /** Forgets everything when another world is ticking. */
    public void enter(Object current) {
        if (world.get() != current) {
            world = new WeakReference<>(current);
            waiting.clear();
            biomes.clear();
            dropped = 0;
        }
    }

    /** A place waits once, however often it is put off. A full list gives up its oldest place. */
    public void defer(P place, long tick) {
        if (waiting.putIfAbsent(place, tick + delay) == null && waiting.size() > capacity) {
            Iterator<P> oldest = waiting.keySet().iterator();
            oldest.next();
            oldest.remove();
            dropped++;
        }
    }

    /** Hands back a few places whose wait is over, oldest first. */
    public void release(long tick, Consumer<P> back) {
        Iterator<Map.Entry<P, Long>> entries = waiting.entrySet().iterator();
        for (int i = 0; i < perTick && entries.hasNext(); i++) {
            Map.Entry<P, Long> next = entries.next();
            if (next.getValue() > tick) {
                return;
            }
            back.accept(next.getKey());
            entries.remove();
        }
    }

    public B biome(K key, Supplier<B> name) {
        B known = biomes.get(key);
        if (known == null) {
            known = name.get();
            biomes.put(key, known);
        }
        return known;
    }

    public int waiting() {
        return waiting.size();
    }

    public long dropped() {
        return dropped;
    }
}
