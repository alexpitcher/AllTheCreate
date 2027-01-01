package uk.alexpitcher.atccompat.mixin;

import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Every living entity asks Clockware, many times a tick, whether a slot holds a given implant. The mod built the
 * implant's default stack to compare with, which draws a random UUID from the secure generator each time. The
 * comparison only looks at the item, so a plain stack answers the same.
 */
@Mixin(targets = "mors.clockware.event.ClockwareTickEvent", remap = false)
public class ClockwareSlotCompareMixin {
    @Redirect(method = "isClockwareOnSlotSameAs",
            at = @At(value = "INVOKE",
                    target = "Lnet/minecraft/world/item/Item;getDefaultInstance()Lnet/minecraft/world/item/ItemStack;"))
    private ItemStack atccompat$plainStack(Item item) {
        return new ItemStack(item);
    }
}
