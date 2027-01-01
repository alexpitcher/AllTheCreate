package uk.alexpitcher.atccompat;

import java.util.HashSet;
import java.util.Optional;
import java.util.Set;

public final class JobSiteTest {
    public static void main(String[] args) {
        Set<String> ready = new HashSet<>();
        require(!JobSite.mustWait(Optional.empty(), ready::contains), "no job site is the mod's own business");
        require(JobSite.mustWait(Optional.of("smithy"), ready::contains), "unfinished terrain is not read");
        ready.add("smithy");
        require(!JobSite.mustWait(Optional.of("smithy"), ready::contains), "the same job site works once it is there");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
