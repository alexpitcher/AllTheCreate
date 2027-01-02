package uk.alexpitcher.atccompat;

import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;

/**
 * A link that has to be looked up on the network. A lookup is tried a few times with a time limit, away from callers
 * that must not wait, and a failed one is forgotten once it has been reported, so that asking again really tries again.
 */
public final class DownloadLink {
    private final Executor executor;
    private final long timeoutMillis;
    private final int attempts;
    private CompletableFuture<String> lookup;

    public DownloadLink(Executor executor, long timeoutMillis, int attempts) {
        this.executor = executor;
        this.timeoutMillis = timeoutMillis;
        this.attempts = attempts;
    }

    /** The link, or a {@link Missing} that says why there is none yet. */
    public String get(Callable<String> fetch, boolean mustNotWait) throws Missing {
        CompletableFuture<String> current;
        synchronized (this) {
            if (lookup == null) {
                lookup = CompletableFuture.supplyAsync(() -> attempt(fetch), executor)
                        .orTimeout(timeoutMillis, TimeUnit.MILLISECONDS);
            }
            current = lookup;
        }
        if (mustNotWait && !current.isDone()) {
            throw new Missing("The download link is still being looked up. Press the button again in a moment.");
        }
        try {
            return current.join();
        } catch (CompletionException e) {
            synchronized (this) {
                if (lookup == current) {
                    lookup = null;
                }
            }
            throw new Missing("The download link could not be looked up (" + e.getCause()
                    + "). Check the connection and press the button again.");
        }
    }

    private String attempt(Callable<String> fetch) {
        Exception last = null;
        for (int i = 0; i < attempts; i++) {
            try {
                return fetch.call();
            } catch (Exception e) {
                last = e;
            }
        }
        throw new CompletionException(last);
    }

    public static final class Missing extends Exception {
        private Missing(String message) {
            super(message);
        }
    }
}
