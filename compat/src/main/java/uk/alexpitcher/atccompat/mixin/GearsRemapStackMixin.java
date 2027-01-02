package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/** Replaces a Gears n' Kinetics mixin that allocated on every call; see AtcMixinCanceller. */
@Mixin(ItemStack.class)
public class GearsRemapStackMixin {
    @ModifyReturnValue(method = "getItem", at = @At("RETURN"))
    private Item atccompat$remap(Item item) {
        return ((ItemStack) (Object) this).isEmpty() ? item : GearsRemaps.item(item);
    }
}
