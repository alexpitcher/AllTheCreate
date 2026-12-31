package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunkSection;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.GearsRemaps;

/** Replaces a Gears n' Kinetics mixin that allocated on every call; see AtcMixinCanceller. */
@Mixin(LevelChunkSection.class)
public class GearsRemapSectionMixin {
    @ModifyReturnValue(
            method = "setBlockState(IIILnet/minecraft/world/level/block/state/BlockState;Z)Lnet/minecraft/world/level/block/state/BlockState;",
            at = @At("RETURN"))
    private BlockState atccompat$remap(BlockState previous) {
        return GearsRemaps.state(previous);
    }
}
