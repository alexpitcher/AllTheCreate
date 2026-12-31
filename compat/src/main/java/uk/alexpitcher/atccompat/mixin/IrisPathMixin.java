package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.resources.ResourceLocation;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** Replaces an Iris mixin that allocated for every character checked; see AtcMixinCanceller. */
@Mixin(ResourceLocation.class)
public class IrisPathMixin {
    @ModifyReturnValue(method = "isValidPath", at = @At("RETURN"))
    private static boolean atccompat$rejectDummy(boolean valid, String path) {
        return valid && !path.equals("DUMMY");
    }

    @ModifyReturnValue(method = "validPathChar", at = @At("RETURN"))
    private static boolean atccompat$allowCapitals(boolean valid, char c) {
        return valid || (c >= 'A' && c <= 'Z');
    }
}
