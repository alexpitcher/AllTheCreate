package uk.alexpitcher.atccompat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

/**
 * Opens every file under a folder once, many at a time. The first opening of a file that was just written can take
 * milliseconds, which virus scanners cause on Windows, and a mod that reads thousands of them one by one waits for
 * each. On one Windows 11 machine, 3955 fresh files took 18 seconds one at a time and 2 seconds sixteen at a time.
 */
public final class FirstRead {
    private static final int AT_ONCE = 16;

    private FirstRead() {}

    /** The files read. One that cannot be read is left for the mod to report when it gets to it. */
    public static int of(Path folder) throws IOException {
        List<Path> files;
        try (Stream<Path> walk = Files.walk(folder)) {
            files = walk.filter(Files::isRegularFile).toList();
        }
        AtomicInteger read = new AtomicInteger();
        // close() waits for the reads. The threads are our own: waiting for a file would hold up the shared ones.
        try (var pool = Executors.newFixedThreadPool(AT_ONCE)) {
            for (Path file : files) {
                pool.execute(() -> {
                    try (var in = Files.newInputStream(file)) {
                        in.transferTo(java.io.OutputStream.nullOutputStream());
                        read.incrementAndGet();
                    } catch (IOException e) {
                        // The mod reads it again and says what is wrong.
                    }
                });
            }
        }
        return read.get();
    }
}
