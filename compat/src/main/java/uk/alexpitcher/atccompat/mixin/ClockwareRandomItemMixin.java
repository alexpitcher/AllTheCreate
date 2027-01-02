package uk.alexpitcher.atccompat.mixin;

import java.util.function.Consumer;
import net.minecraft.core.DefaultedRegistry;
import net.minecraft.world.item.Item;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.KeptItems;

/**
 * Clockware looked through every registered item each time it wanted a random implant, for loot and for each villager
 * trade that JEI's add-ons try out while the game starts. The implants are now found once. The mod still picks the
 * level and the random one itself, from the same items in the same order.
 */
@Mixin(targets = "mors.clockware.utils.ClockwareRandomlyLootFunction", remap = false)
public class ClockwareRandomItemMixin {
    @Unique private static final KeptItems<Item> atccompat$IMPLANTS = new KeptItems<>();

    @Redirect(method = "getRandomClockware(Lnet/minecraft/util/RandomSource;ZI)Lnet/minecraft/world/item/ItemStack;",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/core/DefaultedRegistry;forEach(Ljava/util/function/Consumer;)V"))
    private static void atccompat$onlyImplants(DefaultedRegistry<Item> registry, Consumer<Item> action) {
        Class<?> implant;
        try {
            implant = Class.forName("mors.clockware.item.ClockwareItem");
        } catch (ClassNotFoundException e) {
            throw new IllegalStateException("ATC compat: Clockware no longer has its item class; review this fix", e);
        }
        atccompat$IMPLANTS.forEach(registry, implant::isInstance, action);
    }
}
