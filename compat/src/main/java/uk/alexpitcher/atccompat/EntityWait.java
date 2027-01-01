package uk.alexpitcher.atccompat;

import java.util.function.BooleanSupplier;

/** Whether an entity sits out this tick. Players never do, nor does anything that carries one. */
public final class EntityWait {
    private EntityWait() {
    }

    public static boolean sitsOut(boolean chunkReady, BooleanSupplier carriesPlayer) {
        return !chunkReady && !carriesPlayer.getAsBoolean();
    }
}
