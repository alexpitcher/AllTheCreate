package checks;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;

/** Issue 125: NTGL's tick maps take new entries while they are being read, from the same thread and from others. */
public class Step implements Consumer<Minecraft> {
    @Override
    @SuppressWarnings("unchecked")
    public void accept(Minecraft mc) {
        try {
            Class<?> handler = Class.forName("com.nukateam.ntgl.client.handlers.ClientTickHandler");
            var maps = new ArrayList<Map<Object, Runnable>>();
            for (String name : new String[] {"tickingAnimators", "tickers"}) {
                Field field = handler.getDeclaredField(name);
                field.setAccessible(true);
                maps.add((Map<Object, Runnable>) field.get(null));
                Probe.log("125 " + name + " is " + maps.getLast().getClass().getName());
            }
            var tickers = maps.get(1);
            var add = handler.getMethod("addTicker", Object.class, Runnable.class);
            List<Object> mine = new ArrayList<>();
            for (int i = 0; i < 50; i++) {
                Object key = new Object();
                mine.add(key);
                tickers.put(key, () -> { });
            }
            // Same thread: add while the map is being walked, as a renderer created during a tick would.
            try {
                tickers.forEach((key, action) -> {
                    if (mine.size() < 2000) {
                        Object more = new Object();
                        mine.add(more);
                        tickers.put(more, () -> { });
                    }
                });
                Probe.log("125 adding while walking: no exception, " + mine.size() + " added");
            } catch (RuntimeException failure) {
                Probe.log("125 adding while walking FAILED " + failure);
            }
            // Other threads add while the game's own tick keeps walking the map.
            List<Object> theirs = java.util.Collections.synchronizedList(new ArrayList<>());
            var failures = new java.util.concurrent.atomic.AtomicInteger();
            for (int t = 0; t < 4; t++) {
                new Thread(() -> {
                    for (int i = 0; i < 20000; i++) {
                        Object key = new Object();
                        theirs.add(key);
                        try {
                            add.invoke(null, key, (Runnable) () -> { });
                        } catch (Exception failure) {
                            failures.incrementAndGet();
                        }
                        if (i % 100 == 0) java.util.concurrent.locks.LockSupport.parkNanos(2_000_000L);
                    }
                }, "atc-ntgl-adder-" + t).start();
            }
            int[] ticks = {0};
            Probe.until(() -> {
                if (++ticks[0] < 200) return false;
                mine.forEach(tickers::remove);
                synchronized (theirs) {
                    theirs.forEach(tickers::remove);
                }
                Probe.log("125 game ran " + ticks[0] + " ticks while " + theirs.size() + " entries were added by 4 threads, add failures " + failures.get());
                return true;
            });
        } catch (Exception failure) {
            Probe.log("125 FAILED " + failure);
        }
    }
}
