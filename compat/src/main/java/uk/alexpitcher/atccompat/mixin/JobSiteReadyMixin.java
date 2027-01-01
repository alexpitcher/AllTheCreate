package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.GlobalPos;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import net.minecraft.world.entity.npc.Villager;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.JobSite;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Settlements checks that a villager's work block exists before a job starts. For a work block in a chunk that was
 * still generating, the server waited for it: 10.7 s of 254.7 s in an owner's profile. The condition now answers
 * "not now", as for a villager without a work block. The villager keeps its job site and asks again later.
 */
@Mixin(targets = "dev.breezes.settlements.domain.ai.conditions.JobSiteBlockExistsCondition", remap = false)
public class JobSiteReadyMixin {
    // After the condition has dropped the block it found last time, and before it reads the world.
    @Inject(method = "test(Lnet/minecraft/world/entity/npc/Villager;)Z", cancellable = true,
            at = @At(value = "INVOKE", target = "Ljava/util/Optional;ofNullable(Ljava/lang/Object;)Ljava/util/Optional;"))
    private void atccompat$waitForJobSite(Villager villager, CallbackInfoReturnable<Boolean> cir) {
        if (JobSite.mustWait(villager.getBrain().getMemory(MemoryModuleType.JOB_SITE).map(GlobalPos::pos),
                pos -> LoadedChunks.isReady(villager.level(), pos))) {
            cir.setReturnValue(false);
        }
    }
}
