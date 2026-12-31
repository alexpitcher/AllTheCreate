package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/** Replaces a Gears n' Kinetics mixin that allocated on every call; see AtcMixinCanceller. */
@Mixin(Block.class)
public class GearsRemapBlockMixin {
    @ModifyReturnValue(method = "defaultBlockState", at = @At("RETURN"))
    private BlockState atccompat$remap(BlockState state) {
        return GearsRemaps.state(state);
    }
}
