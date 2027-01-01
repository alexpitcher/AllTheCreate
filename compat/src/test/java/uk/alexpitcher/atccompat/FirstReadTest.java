package uk.alexpitcher.atccompat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;

public final class FirstReadTest {
    public static void main(String[] args) throws IOException {
        Path folder = Files.createTempDirectory("atc-first-read");
        try {
            Files.createDirectories(folder.resolve("a/b"));
            for (int i = 0; i < 100; i++) {
                Files.writeString(folder.resolve(i % 2 == 0 ? "a" : "a/b").resolve(i + ".txt"), "x");
            }
            int read = FirstRead.of(folder);
            if (read != 100) {
                throw new AssertionError("read " + read + " of 100 files");
            }
        } finally {
            try (var walk = Files.walk(folder)) {
                for (Path path : walk.sorted(Comparator.reverseOrder()).toList()) {
                    Files.delete(path);
                }
            }
        }
    }
}
