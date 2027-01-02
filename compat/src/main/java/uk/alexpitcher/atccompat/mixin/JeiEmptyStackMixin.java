package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.sugar.Local;
import com.mojang.logging.LogUtils;
import java.util.Collection;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** JEI reports empty creative tab entries by object hash only. Name the tab so its mod can be fixed. */
@Pseudo
@Mixin(targets = "mezz.jei.library.plugins.vanilla.ingredients.ItemStackListFactory", remap = false)
public class JeiEmptyStackMixin {
    @Inject(method = "addFromTab", at = @At("HEAD"))
    private static void atccompat$nameTab(CallbackInfo ci, @Local(argsOnly = true) CreativeModeTab tab,
                                          @Local(argsOnly = true) Collection<ItemStack> stacks) {
        long empty = stacks.stream().filter(ItemStack::isEmpty).count();
        if (empty > 0) {
            LogUtils.getLogger().warn("ATC compat: creative tab {} gave JEI {} empty stacks",
                    BuiltInRegistries.CREATIVE_MODE_TAB.getKey(tab), empty);
        }
    }
}
