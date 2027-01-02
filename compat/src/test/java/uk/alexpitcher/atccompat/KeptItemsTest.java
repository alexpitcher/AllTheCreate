package uk.alexpitcher.atccompat;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class KeptItemsTest {
    public static void main(String[] args) {
        KeptItems<String> kept = new KeptItems<>();
        AtomicInteger looked = new AtomicInteger();
        List<String> early = new ArrayList<>();
        kept.forEach(List.of("stone"), item -> item.startsWith("implant"), early::add);
        require(early.isEmpty(), "nothing to find yet");

        List<String> all = List.of("implant_b", "stone", "implant_a", "dirt");
        for (int call = 0; call < 500; call++) {
            List<String> seen = new ArrayList<>();
            kept.forEach(all, item -> {
                looked.incrementAndGet();
                return item.startsWith("implant");
            }, seen::add);
            require(seen.equals(List.of("implant_b", "implant_a")), "the same items in the same order every time");
        }
        require(looked.get() == all.size(), "the full list is searched once");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
