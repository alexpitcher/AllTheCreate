package checks;

import java.nio.file.Files;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryType;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.server.MinecraftServer;

/**
 * Issues 90 and 150: fly over new default terrain for half an hour in single player. Logs tick percentiles and memory
 * every minute, the stack of a server thread silent for two seconds or a render thread silent for five, and keeps a
 * Java flight recording.
 */
public class Step implements Consumer<Minecraft> {
    private static final long RUN = Files.exists(Probe.DIR.resolve("soak-short")) ? 7 * 60_000L : 30 * 60_000L;
    private final java.util.List<Double> minuteTicks = new java.util.ArrayList<>(), allTicks = new java.util.ArrayList<>();
    private long tickStart;
    private jdk.jfr.Recording recording;

    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        long start = System.currentTimeMillis();
        var finished = new java.util.concurrent.atomic.AtomicBoolean();
        double x0 = mc.player.getX(), z0 = mc.player.getZ();
        net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(net.neoforged.neoforge.event.tick.ServerTickEvent.Pre.class,
                e -> tickStart = System.nanoTime());
        net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(net.neoforged.neoforge.event.tick.ServerTickEvent.Post.class, e -> {
            if (!finished.get() && tickStart != 0) {
                synchronized (minuteTicks) {
                    minuteTicks.add((System.nanoTime() - tickStart) / 1e6);
                }
            }
        });
        try {
            recording = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
            recording.setToDisk(true);
            recording.setMaxSize(1L << 30);
            recording.start();
        } catch (Exception failure) {
            Probe.log("no flight recording: " + failure);
        }
        server.execute(() -> server.getCommands().performPrefixedCommand(
                server.createCommandSourceStack().withSuppressedOutput(), "gamemode creative @a"));
        watch("server", finished, () -> {
            var answered = new java.util.concurrent.CountDownLatch(1);
            server.execute(answered::countDown);
            return answered;
        });
        watch("render", finished, () -> {
            var answered = new java.util.concurrent.CountDownLatch(1);
            mc.execute(answered::countDown);
            return answered;
        });
        long[] next = {start + 2_000, start + 60_000};
        double[] gone = {0};
        Probe.until(() -> {
            long now = System.currentTimeMillis();
            if (now >= next[0]) {
                next[0] = now + 2_000;
                gone[0] += 20;
                double x = x0 + gone[0], z = z0;
                server.execute(() -> server.getPlayerList().getPlayers().forEach(p -> {
                            p.getAbilities().flying = true;
                            p.onUpdateAbilities();
                            p.teleportTo(server.overworld(), x, 180, z, -90, 30);
                        }));
            }
            if (now >= next[1]) {
                next[1] = now + 60_000;
                report(mc, server, (now - start) / 60_000, gone[0]);
            }
            if (now - start < RUN) {
                return false;
            }
            finished.set(true);
            Probe.shot("soak-end");
            Probe.log("all ticks: " + percentiles(allTicks));
            if (recording != null) {
                try {
                    recording.dump(Probe.DIR.resolve("out/soak.jfr"));
                } catch (Exception failure) {
                    Probe.log("no flight recording: " + failure);
                }
                recording.close();
            }
            Probe.log("soak finished");
            return true;
        });
    }

    private void report(Minecraft mc, MinecraftServer server, long minute, double gone) {
        long held = 0;
        for (var pool : ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getType() == MemoryType.HEAP && pool.getCollectionUsage() != null) {
                held += pool.getCollectionUsage().getUsed();
            }
        }
        long collections = 0, collecting = 0;
        for (var gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            collections += gc.getCollectionCount();
            collecting += gc.getCollectionTime();
        }
        java.util.List<Double> ticks;
        synchronized (minuteTicks) {
            ticks = new java.util.ArrayList<>(minuteTicks);
            minuteTicks.clear();
        }
        allTicks.addAll(ticks);
        Probe.log("minute " + minute + " ticks: " + percentiles(ticks) + ", chunks loaded "
                + server.overworld().getChunkSource().getLoadedChunksCount());
        var heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        Probe.log(String.format("minute %d: flown %.0f, heap %d MB of %d, after collection %d MB, collections %d taking %d s, "
                        + "server tick %.1f ms, fps %d", minute, gone, heap.getUsed() >> 20, heap.getMax() >> 20, held >> 20,
                collections, collecting / 1000, server.getAverageTickTimeNanos() / 1e6, mc.getFps()));
    }

    private static String percentiles(java.util.List<Double> ticks) {
        if (ticks.isEmpty()) {
            return "none";
        }
        var sorted = ticks.stream().sorted().toList();
        return String.format("%d, p50 %.0f ms, p95 %.0f ms, p99 %.0f ms, max %.0f ms, over 5 s %d", sorted.size(),
                sorted.get(sorted.size() / 2), sorted.get(sorted.size() * 95 / 100), sorted.get(sorted.size() * 99 / 100),
                sorted.get(sorted.size() - 1), sorted.stream().filter(t -> t > 5000).count());
    }

    private void watch(String name, java.util.concurrent.atomic.AtomicBoolean finished,
            java.util.function.Supplier<java.util.concurrent.CountDownLatch> ping) {
        var thread = new Thread(() -> {
            try {
                while (!finished.get()) {
                    long asked = System.currentTimeMillis();
                    var answered = ping.get();
                    int patience = name.equals("server") ? 2 : 5;
                    if (!answered.await(patience, java.util.concurrent.TimeUnit.SECONDS)) {
                        var stack = new StringBuilder("STALL " + name + " over " + patience + " s");
                        Thread.getAllStackTraces().forEach((t, frames) -> {
                            if (t.getName().equals(name.equals("server") ? "Server thread" : "Render thread")) {
                                for (int i = 0; i < Math.min(frames.length, 45); i++) stack.append("\n    at ").append(frames[i]);
                            }
                        });
                        Probe.log(stack.toString());
                        if (!answered.await(8, java.util.concurrent.TimeUnit.SECONDS)) {
                            var later = new StringBuilder("STALL " + name + " still, 8 s on");
                            Thread.getAllStackTraces().forEach((t, frames) -> {
                                if (t.getName().equals(name.equals("server") ? "Server thread" : "Render thread")) {
                                    for (int i = 0; i < Math.min(frames.length, 45); i++) later.append("\n    at ").append(frames[i]);
                                }
                            });
                            Probe.log(later.toString());
                            answered.await();
                        }
                        Probe.log("STALL " + name + " ended after " + (System.currentTimeMillis() - asked) / 1000.0 + " s");
                    }
                    java.util.concurrent.locks.LockSupport.parkNanos(500_000_000L);
                }
            } catch (InterruptedException stop) {
                Thread.currentThread().interrupt();
            }
        }, "atcprobe-watch-" + name);
        thread.setDaemon(true);
        thread.start();
    }
}
