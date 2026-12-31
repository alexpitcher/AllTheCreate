package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import net.minecraft.core.SectionPos;
import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Isotope 0.2.0 samples three random columns around each player every other tick.
 * hasChunkAt accepts chunks still generating, so sample's first getHeight can block the entire server.
 * Skip only this environmental plant sample until a full chunk exists; the next normal sampling pass
 * can pick it again. Do not alter reactor physics, radiation dose or the sampling cadence.
 */
@Mixin(targets = "dev.isotopelib.biology.plants.PlantEvents", remap = false)
public abstract class IsotopePlantMixin {
    @Unique private static boolean atccompat$reported;

    @Inject(method = "sample(Lnet/minecraft/server/level/ServerLevel;II)V",
            at = @At("HEAD"), cancellable = true)
    private static void atccompat$skipUnfinishedColumn(ServerLevel level, int x, int z, CallbackInfo ci) {
        if (!LoadedChunks.isReady(level, SectionPos.blockToSectionCoord(x), SectionPos.blockToSectionCoord(z))) {
            if (!atccompat$reported) {
                atccompat$reported = true;
                LogUtils.getLogger().info("ATC compat: skipped an Isotope plant sample in unfinished terrain");
            }
            ci.cancel();
        }
    }
}
