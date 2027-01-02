package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import com.llamalad7.mixinextras.sugar.Share;
import com.llamalad7.mixinextras.sugar.ref.LocalRef;
import com.mojang.logging.LogUtils;
import java.util.Collection;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.DistinctFacadeCandidates;

/**
 * AE2 19.2.17 builds facade variants by scanning every creative tab. The same
 * eligible item can appear in several tabs; each visit repeats the expensive
 * block-state shape check before AE2 deduplicates the result. Only unmodified
 * nonempty BlockItems are eligible, and the generated facade stores just their
 * item holder. Preserve the first visit of each eligible Item, in source order.
 * The shared references are method-local and never survive a tab rebuild.
 */
@Mixin(targets = "appeng.core.FacadeCreativeTab", remap = false)
public abstract class Ae2FacadeTabMixin {
    @ModifyExpressionValue(method = "buildDisplayItems", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/item/CreativeModeTab;getDisplayItems()Ljava/util/Collection;"))
    private static Collection<ItemStack> atccompat$uniqueCandidates(Collection<ItemStack> stacks,
            @Share("atccompat$seen") LocalRef<DistinctFacadeCandidates<ItemStack, Item>> seen) {
        if (seen.get() == null) {
            seen.set(new DistinctFacadeCandidates<>());
        }
        return seen.get().filter(stacks, stack ->
                stack.isEmpty() || !stack.getComponentsPatch().isEmpty()
                        || !(stack.getItem() instanceof BlockItem) ? null : stack.getItem());
    }

    @Inject(method = "buildDisplayItems", at = @At("RETURN"))
    private static void atccompat$report(CreativeModeTab.ItemDisplayParameters parameters,
            CreativeModeTab.Output output, CallbackInfo ci,
            @Share("atccompat$seen") LocalRef<DistinctFacadeCandidates<ItemStack, Item>> seen) {
        if (seen.get() != null) {
            LogUtils.getLogger().info("ATC compat: AE2 facade tab evaluated {} distinct candidates, skipped {} duplicate checks",
                    seen.get().distinct(), seen.get().duplicates());
        }
    }
}
