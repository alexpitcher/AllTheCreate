package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/** Replaces a Gears n' Kinetics mixin that allocated on every call; see AtcMixinCanceller. */
@Mixin(Item.class)
public class GearsRemapItemMixin {
    @ModifyReturnValue(method = "getDefaultInstance", at = @At("RETURN"))
    private ItemStack atccompat$remap(ItemStack stack) {
        return GearsRemaps.stack(stack);
    }
}
