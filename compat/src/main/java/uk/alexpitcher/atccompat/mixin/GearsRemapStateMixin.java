package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockBehaviour;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/** Replaces a Gears n' Kinetics mixin that allocated on every call; see AtcMixinCanceller. */
@Mixin(BlockBehaviour.BlockStateBase.class)
public class GearsRemapStateMixin {
    @ModifyReturnValue(method = "getBlock", at = @At("RETURN"))
    private Block atccompat$remap(Block block) {
        return GearsRemaps.block(block);
    }
}
