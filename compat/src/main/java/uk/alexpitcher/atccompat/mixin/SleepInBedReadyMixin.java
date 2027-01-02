package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.GlobalPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.behavior.SleepInBed;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.JobSite;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * A villager reads its bed to see whether it can lie down in it. With the bed in a chunk that was still generating,
 * the server waited for it: all five villager waits of a normal-terrain run. It now does not go to bed yet.
 */
@Mixin(SleepInBed.class)
public class SleepInBedReadyMixin {
    @Inject(method = "checkExtraStartConditions", at = @At("HEAD"), cancellable = true)
    private void atccompat$waitForBed(ServerLevel level, LivingEntity owner, CallbackInfoReturnable<Boolean> cir) {
        if (JobSite.mustWait(owner.getBrain().getMemory(MemoryModuleType.HOME).map(GlobalPos::pos),
                pos -> LoadedChunks.isReady(level, pos))) {
            cir.setReturnValue(false);
        }
    }
}
