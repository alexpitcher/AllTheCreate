package uk.alexpitcher.atccompat;

import java.lang.reflect.Method;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;

/** Tells Pollution of the Realms that a furnace used up fuel, through the handler its own patches call. */
public final class AdpotherEmissions {
    private static final Method FUEL_BURNED = find();

    private AdpotherEmissions() {
    }

    private static Method find() {
        try {
            return Class.forName("com.endertech.minecraft.mods.adpother.events.WorldEvents")
                    .getMethod("onFurnaceFuelBurned", ItemStack.class, int.class, BlockEntity.class);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Pollution of the Realms no longer has its fuel handler; review this fix", e);
        }
    }

    public static void fuelBurned(ItemStack fuel, int count, Object furnace) {
        try {
            FUEL_BURNED.invoke(null, fuel, count, furnace);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Pollution of the Realms could not record burned fuel", e);
        }
    }
}
