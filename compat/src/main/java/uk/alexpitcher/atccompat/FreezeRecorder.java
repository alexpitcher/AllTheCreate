package uk.alexpitcher.atccompat;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.io.Writer;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.LocalTime;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executor;
import java.util.function.Consumer;

/**
 * Writes down what the world and the game window are doing while they stand still, in logs/atccompat-freezes.log.
 *
 * ModernFix also notices a server tick of 40 seconds, but only then asks for every thread with all its locks. Java
 * has to go through the whole heap for those, so a game that is closed in the meantime leaves nothing. This starts
 * after 5 seconds, never asks for locks, and writes each line to the file at once.
 *
 * "Not answering" means that a small task given to the thread was not run. A server that is far behind runs such
 * tasks only after three more ticks, so ticks of two seconds each can show up here too. The stacks tell them apart.
 *
 * It uses nothing of Minecraft, so that its test can run without the game. It never stops or changes the game.
 */
public final class FreezeRecorder extends Thread {
    private static final int FRAMES = 60;
    private static final int THREADS_SHOWN = 8;

    /** The times in milliseconds. A test uses shorter ones. */
    public record Times(long look, long frozen, long everyThread, long summary) {
        public static final Times NORMAL = new Times(500, 5_000, 15_000, 30_000);
    }

    private static final class Watched {
        final String name;
        final Thread thread;
        final Executor tasks;
        volatile long answered;
        long asked;
        Freeze freeze;

        Watched(String name, Thread thread, Executor tasks) {
            this.name = name;
            this.thread = thread;
            this.tasks = tasks;
        }
    }

    private static final class Freeze {
        final Map<List<StackTraceElement>, Integer> stacks = new HashMap<>();
        List<StackTraceElement> written = List.of();
        int last;
        long everyThreadAt;
    }

    private final List<Watched> watched = new CopyOnWriteArrayList<>();
    private final Path file;
    private final long limit;
    private final Times times;
    private final Consumer<String> log;
    private final com.sun.management.ThreadMXBean threads;
    private Map<Long, Long> allocated = Map.of();
    private long allocatedAt;
    private long collected;
    private long written;
    private Writer out;
    private final HeapHistogram histogram = new HeapHistogram(new HeapHistogram.Level(85, 20), new HeapHistogram.Level(95, 50));
    private int histogramDue;

    public FreezeRecorder(Path file, long limit, Times times, Consumer<String> log) {
        super("ATC freeze recorder");
        setDaemon(true);
        setPriority(MAX_PRIORITY);
        this.file = file;
        this.limit = limit;
        this.times = times;
        this.log = log;
        threads = ManagementFactory.getThreadMXBean() instanceof com.sun.management.ThreadMXBean bean
                && bean.isThreadAllocatedMemorySupported() ? bean : null;
    }

    /** Tasks given to this executor must run on the thread, as those of a server and of the client do. */
    public void watch(String name, Thread thread, Executor tasks) {
        forget(name);
        watched.add(new Watched(name, thread, tasks));
    }

    public void forget(String name) {
        watched.removeIf(w -> w.name.equals(name));
    }

    /** Beside the log while a test forces a collection; tools/join.py makes it. */
    static final String FORCED_COLLECTION = "atccompat-forced-collection";

    private static long now() {
        return System.nanoTime() / 1_000_000;
    }

    @Override
    public void run() {
        try {
            open();
            long before = now(), summary = before;
            measureAllocation();
            collected = collectionTime();
            while (!isInterrupted()) {
                sleep(times.look);
                long now = now();
                if (watched.isEmpty()) {
                    before = now;
                    continue;
                }
                if (now - before > times.look + times.frozen) {
                    // This thread stood still too, so it was Java itself (most likely a collection) or a sleeping computer.
                    // The tests force a collection to measure memory, and say so with a file while they do it.
                    if (Files.exists(file.resolveSibling(FORCED_COLLECTION))) {
                        line("A test forced a memory collection, which paused the game for " + seconds(now - before));
                    } else {
                        line("Everything in the game stood still for " + seconds(now - before) + ", collecting memory took "
                                + seconds(collectionTime() - collected) + " since the last summary");
                        log.accept("the whole game stood still for " + seconds(now - before) + ", see " + file);
                    }
                }
                before = now;
                for (Watched w : watched) {
                    look(w, now);
                }
                if (now - summary >= times.summary) {
                    summary = now;
                    summary();
                }
                if (histogramDue > 0) {
                    int level = histogramDue;
                    histogramDue = 0;
                    line("Memory passed " + level + "% of the maximum and collecting it takes long. Largest classes after a full collection, which pauses the game:\n"
                            + HeapHistogram.take(40));
                    before = now(); // The pause was ours, not a freeze of the game.
                }
            }
        } catch (InterruptedException e) {
            // The game is closing
        } catch (IOException | UncheckedIOException e) {
            log.accept("freezes are not being recorded: " + e);
        } finally {
            close();
        }
    }

    private void look(Watched w, long now) {
        if (!w.thread.isAlive()) {
            watched.remove(w); // After a crash nobody calls forget.
            return;
        }
        if (w.asked == 0 || w.answered >= w.asked) {
            if (w.freeze != null) {
                String message = "the " + w.name + " did not answer for " + seconds(w.answered - w.asked);
                line("END " + message);
                summary();
                log.accept(message + ", see " + file);
                w.freeze = null;
            }
            if (now - w.asked >= 1_000 || w.asked == 0) {
                long asked = now;
                w.asked = asked;
                try {
                    // Never before the question, also when both fall in one millisecond
                    w.tasks.execute(() -> w.answered = Math.max(now(), asked));
                } catch (RuntimeException e) {
                    watched.remove(w); // It takes no more tasks: it is stopping.
                }
            }
            return;
        }
        long still = now - w.asked;
        if (still < times.frozen) {
            return;
        }
        if (w.freeze == null) {
            w.freeze = new Freeze();
            line("START the " + w.name + " has not answered for " + seconds(still));
            log.accept("the " + w.name + " has not answered for " + seconds(still) + ", recording it in " + file);
        }
        List<StackTraceElement> stack = Arrays.asList(w.thread.getStackTrace());
        Integer known = w.freeze.stacks.get(stack);
        if (known == null) {
            known = w.freeze.stacks.size() + 1;
            w.freeze.stacks.put(stack, known);
            line(seconds(still) + " " + w.thread.getName() + " (" + w.thread.getState() + "), stack " + known + ":\n"
                    + frames(stack, w.freeze.written, known - 1));
            w.freeze.written = stack;
        } else if (known != w.freeze.last) {
            line(seconds(still) + " back at stack " + known);
        }
        w.freeze.last = known;
        if (w.freeze.everyThreadAt == 0 || still - w.freeze.everyThreadAt >= times.everyThread) {
            w.freeze.everyThreadAt = still;
            summary();
            others(w.thread);
        }
    }

    private void others(Thread frozen) {
        // Without locks, so that this stays cheap
        for (ThreadInfo info : ManagementFactory.getThreadMXBean().dumpAllThreads(false, false)) {
            if (info.getThreadId() == frozen.threadId()) {
                if (info.getLockName() == null) {
                    continue;
                }
                line("It waits for " + info.getLockName() + (info.getLockOwnerName() == null ? "" : ", held by " + info.getLockOwnerName()));
            } else if (info.getThreadId() != threadId() && !info.getThreadName().equals("Reference Handler") && info.getStackTrace().length > 0
                    && (info.getThreadState() == State.RUNNABLE && !info.isInNative() || info.getThreadState() == State.BLOCKED)) {
                line("Also busy: " + info.getThreadName() + " (" + info.getThreadState() + ")\n" + frames(Arrays.asList(info.getStackTrace()), List.of(), 0));
            }
        }
    }

    /** Memory in use, and who allocated how much since the last summary. */
    private void summary() {
        if (now() - allocatedAt < 1_000) {
            return; // Too short to say anything
        }
        Map<Long, Long> old = allocated;
        long since = allocatedAt;
        measureAllocation();
        // Measured here and not taken from the caller: a collection may have stopped this thread in between.
        long gc = collectionTime(), took = allocatedAt - since;
        Runtime java = Runtime.getRuntime();
        StringBuilder text = new StringBuilder("Memory " + mb(java.totalMemory() - java.freeMemory()) + " of " + mb(java.maxMemory())
                + " MB used, collecting took " + seconds(gc - collected) + " of the last " + seconds(took));
        int level = histogram.due(java.totalMemory() - java.freeMemory(), java.maxMemory(), gc - collected, took);
        histogramDue = Math.max(histogramDue, level);
        collected = gc;
        if (threads != null) {
            Map<String, Long> groups = new HashMap<>();
            long total = 0;
            for (ThreadInfo info : threads.getThreadInfo(allocated.keySet().stream().mapToLong(Long::longValue).toArray())) {
                if (info != null) {
                    long bytes = Math.max(0, allocated.get(info.getThreadId()) - old.getOrDefault(info.getThreadId(), 0L));
                    total += bytes;
                    // Worker-3 and Worker-12 are one group.
                    groups.merge(info.getThreadName().replaceAll("\\d+", "#"), bytes, Long::sum);
                }
            }
            text.append(", allocating ").append(mb(total * 1000 / took)).append(" MB/s:");
            groups.entrySet().stream().sorted(Map.Entry.comparingByValue(Comparator.reverseOrder())).limit(THREADS_SHOWN)
                    .forEach(e -> text.append(' ').append(e.getKey()).append(' ').append(mb(e.getValue() * 1000 / took)).append(';'));
        }
        line(text.toString());
    }

    private void measureAllocation() {
        if (threads != null) {
            long[] ids = threads.getAllThreadIds(), bytes = threads.getThreadAllocatedBytes(ids);
            Map<Long, Long> found = new HashMap<>();
            for (int i = 0; i < ids.length; i++) {
                if (bytes[i] >= 0) {
                    found.put(ids[i], bytes[i]);
                }
            }
            allocated = found;
        }
        allocatedAt = now();
    }

    private static long collectionTime() {
        return ManagementFactory.getGarbageCollectorMXBeans().stream().mapToLong(GarbageCollectorMXBean::getCollectionTime).sum();
    }

    /** Without what the stack has in common with the one written before it, which is most of it in a long freeze. */
    private static String frames(List<StackTraceElement> stack, List<StackTraceElement> before, int number) {
        int same = 0;
        while (same < Math.min(stack.size(), before.size())
                && stack.get(stack.size() - 1 - same).equals(before.get(before.size() - 1 - same))) {
            same++;
        }
        StringBuilder text = new StringBuilder();
        int own = stack.size() - same;
        stack.stream().limit(Math.min(own, FRAMES)).forEach(frame -> text.append("    at ").append(frame).append('\n'));
        if (own > FRAMES) {
            text.append("    ... ").append(own - FRAMES).append(" more\n");
        }
        if (same > 0) {
            text.append("    ... then the last ").append(same).append(" of stack ").append(number).append('\n');
        }
        return text.toString().stripTrailing();
    }

    private static long mb(long bytes) {
        return bytes >> 20;
    }

    private static String seconds(long ms) {
        return ms / 1000 + "." + ms % 1000 / 100 + "s";
    }

    private void open() throws IOException {
        Files.createDirectories(file.toAbsolutePath().getParent());
        if (Files.exists(file)) {
            // A game that was closed during a freeze is often started again before anyone looks.
            Files.move(file, file.resolveSibling(file.getFileName().toString().replace(".log", "-previous.log")), StandardCopyOption.REPLACE_EXISTING);
        }
        out = Files.newBufferedWriter(file);
    }

    private void line(String text) {
        if (written > limit) {
            return;
        }
        String whole = LocalTime.now().truncatedTo(ChronoUnit.MILLIS) + " " + text + "\n";
        written += whole.length();
        try {
            out.write(written > limit ? "The file is full, so nothing more is recorded.\n" : whole);
            out.flush();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private void close() {
        try {
            if (out != null) {
                out.close();
            }
        } catch (IOException e) {
            log.accept("closing " + file + " failed: " + e);
        }
    }
}
