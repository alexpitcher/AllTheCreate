package uk.alexpitcher.atccompat;

public final class EntityWaitTest {
    public static void main(String[] args) {
        require(EntityWait.sitsOut(false, () -> false), "an entity in an unfinished chunk waits");
        require(!EntityWait.sitsOut(true, () -> {
            throw new AssertionError("riders are not searched when the chunk is ready");
        }), "an entity in a ready chunk ticks");
        require(!EntityWait.sitsOut(false, () -> true), "players and their vehicles are never held back");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
