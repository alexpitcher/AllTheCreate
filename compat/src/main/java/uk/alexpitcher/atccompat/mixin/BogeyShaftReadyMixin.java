package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Loconautics looks for the other end of a bogey shaft's link wherever it is. In a chunk that was still generating,
 * the server waited for it: 12.7 s in a normal-terrain run. Nothing is there to link to until the chunk is.
 */
@Mixin(targets = "com.lycoris.loconautics.content.bearingaxle.BogeyShaft", remap = false)
public class BogeyShaftReadyMixin {
    @Redirect(method = "staleLink", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/Level;getBlockEntity(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;"))
    private static BlockEntity atccompat$onlyReadyPartner(Level level, BlockPos pos) {
        return level.isClientSide || LoadedChunks.isReady(level, pos) ? level.getBlockEntity(pos) : null;
    }
}
