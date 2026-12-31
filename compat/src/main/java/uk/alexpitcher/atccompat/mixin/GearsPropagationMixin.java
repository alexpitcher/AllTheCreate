package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Gears n' Kinetics looks at the blocks next to every kinetic block for its own shafts, without checking that their
 * chunk is there, so the server waited for it to generate. A chunk that is not ready now counts as air. Create does
 * the same, and connects the two sides when the other chunk loads and its own blocks look back.
 */
@Mixin(targets = "dev.lopyluna.gnkinetics.register.GearsRotationPropagation", remap = false)
public class GearsPropagationMixin {
    @Redirect(
            method = {"addPropagationLocations", "removePropagationLocations"},
            at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/Level;getBlockState(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/state/BlockState;"))
    private static BlockState atccompat$airUntilReady(Level level, BlockPos pos) {
        return level.isClientSide || LoadedChunks.isReady(level, pos) ? level.getBlockState(pos) : Blocks.AIR.defaultBlockState();
    }

    @Redirect(
            method = "addPropagationLocations",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/Level;isLoaded(Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$chunkIsReady(Level level, BlockPos pos) {
        return LoadedChunks.isReady(level, pos);
    }
}
