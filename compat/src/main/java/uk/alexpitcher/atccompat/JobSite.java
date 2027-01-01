package uk.alexpitcher.atccompat;

import java.util.Optional;
import java.util.function.Predicate;

/** Whether a villager's job site can be looked at now. A villager without one is left to the mod. */
public final class JobSite {
    private JobSite() {
    }

    public static <P> boolean mustWait(Optional<P> site, Predicate<P> ready) {
        return site.isPresent() && !ready.test(site.get());
    }
}
