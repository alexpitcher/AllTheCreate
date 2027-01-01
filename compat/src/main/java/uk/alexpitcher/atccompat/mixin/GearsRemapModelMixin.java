package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import net.minecraft.client.resources.model.BlockStateModelLoader;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/**
 * Gears n' Kinetics makes getBlock() report its replacement for the DnDesires and Design n' Decor parts. The model
 * loader then matches none of the old block's states to its own blockstate file and logs each one as missing.
 */
@Mixin(BlockStateModelLoader.class)
public class GearsRemapModelMixin {
    @WrapOperation(method = "lambda$predicate$12", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/block/state/BlockState;is(Lnet/minecraft/world/level/block/Block;)Z"))
    private static boolean atccompat$matchRemapped(BlockState state, Block block, Operation<Boolean> original) {
        return original.call(state, block) || original.call(state, GearsRemaps.block(block));
    }
}
