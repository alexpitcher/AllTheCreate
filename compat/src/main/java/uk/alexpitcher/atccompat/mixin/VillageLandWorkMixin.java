package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Better Than Village levels the land of a village and looked at ground that was still being generated, up to 16 blocks
 * past the column it had checked. In a new world the server stood still for up to 22 seconds. A column now counts as
 * loaded when the chunks around it can be read as well. The mod skips the others and looks again later.
 * <p>
 * Its lamp posts asked the same question, and waited the same way when they read the height of the ground. A planned
 * lamp whose chunk is not ready stays planned.
 */
@Mixin(targets = {
        "net.betterthanvillage.construction.LampPosts",
        "net.betterthanvillage.construction.LandWork"}, remap = false)
public class VillageLandWorkMixin {
    private static final int MARGIN = 16;

    @Redirect(method = "*", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;isLoaded(Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$groundIsReady(ServerLevel level, BlockPos pos) {
        return LoadedChunks.isReady(level, pos)
                && LoadedChunks.isReady(level, pos.offset(-MARGIN, 0, -MARGIN), pos.offset(MARGIN, 0, MARGIN));
    }
}
