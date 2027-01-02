package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.concurrent.atomic.AtomicBoolean;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.util.datafix.DataFixTypes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.RailwayStructureFixes;

/** Avoid Steam 'n' Rails' second, custom DFU pass over unrelated structure templates. */
@Mixin(targets = "com.railwayteam.railways.base.datafixerapi.DataFixesInternalsImpl", remap = false)
public abstract class RailwayStructureDfuMixin {
    @Unique private static final AtomicBoolean atccompat$reported = new AtomicBoolean();

    @Inject(method = "updateWithAllFixers(Lnet/minecraft/util/datafix/DataFixTypes;Lnet/minecraft/nbt/CompoundTag;)Lnet/minecraft/nbt/CompoundTag;",
            at = @At("HEAD"), cancellable = true)
    private void atccompat$skipUnrelatedStructure(DataFixTypes type, CompoundTag data,
                                                 CallbackInfoReturnable<CompoundTag> cir) {
        if (RailwayStructureFixes.canSkip(type, data)) {
            if (atccompat$reported.compareAndSet(false, true)) {
                LogUtils.getLogger().info("ATC compat: bypassed Steam 'n' Rails custom DFU on a non-railway structure");
            }
            cir.setReturnValue(data);
        }
    }
}
