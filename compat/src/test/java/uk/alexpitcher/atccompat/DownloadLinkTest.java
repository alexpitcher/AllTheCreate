package uk.alexpitcher.atccompat;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;

public final class DownloadLinkTest {
    public static void main(String[] args) throws Exception {
        List<Runnable> queued = new ArrayList<>();
        Executor later = queued::add;
        DownloadLink link = new DownloadLink(later, 60_000, 3);
        AtomicInteger calls = new AtomicInteger();

        require(message(link, () -> {
            calls.incrementAndGet();
            throw new IOException("Connection reset");
        }).contains("still being looked up"), "a caller that must not wait is told to come back");
        require(calls.get() == 0, "nothing is fetched on that caller's thread");
        queued.remove(0).run();
        require(calls.get() == 3, "the lookup is tried three times and no more");
        require(message(link, () -> "unused").contains("Connection reset"), "the failure is shown");

        require(message(link, () -> "https://example.test/ffmpeg.zip").contains("still being looked up"),
                "after a reported failure, asking again starts a new lookup");
        queued.remove(0).run();
        require(link.get(() -> "unused", true).equals("https://example.test/ffmpeg.zip"), "the new lookup is used");

        DownloadLink waiting = new DownloadLink(Runnable::run, 60_000, 3);
        AtomicInteger flaky = new AtomicInteger();
        require(waiting.get(() -> {
            if (flaky.incrementAndGet() < 3) {
                throw new IOException("Connection reset");
            }
            return "ok";
        }, false).equals("ok"), "a caller that may wait gets the link after a passing fault");

        DownloadLink hung = new DownloadLink(task -> { }, 20, 3);
        try {
            hung.get(() -> "never", false);
            throw new AssertionError("a lookup that never ends is given up");
        } catch (DownloadLink.Missing expected) {
        }
    }

    private static String message(DownloadLink link, java.util.concurrent.Callable<String> fetch) {
        try {
            link.get(fetch, true);
        } catch (DownloadLink.Missing missing) {
            return missing.getMessage();
        }
        throw new AssertionError("expected no link");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
