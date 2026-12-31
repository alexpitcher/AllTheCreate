package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.concurrent.atomic.AtomicBoolean;
import net.minecraft.world.entity.MobSpawnType;
import net.neoforged.neoforge.event.entity.living.MobSpawnEvent.FinalizeSpawn;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Isotope's quiet-zone spawn veto calls DoseField.at on the full ServerLevel, even from
 * generation workers. Its radiation rays can synchronously request the chunk being
 * generated, causing a circular wait with the server thread. Generation is not a safe
 * time to sample a live radiation field. Restrict the veto to ordinary natural spawning
 * on the level thread; normal radiation dose, mutations and later spawning stay intact.
 */
@Mixin(targets = "dev.isotopelib.biology.animals.Animals", remap = false)
public abstract class IsotopeAnimalSpawnMixin {
    @Unique private static final AtomicBoolean atccompat$reported = new AtomicBoolean();

    @Inject(method = "onFinalizeSpawn(Lnet/neoforged/neoforge/event/entity/living/MobSpawnEvent$FinalizeSpawn;)V",
            at = @At("HEAD"), cancellable = true)
    private static void atccompat$skipGenerationVeto(FinalizeSpawn event, CallbackInfo ci) {
        MobSpawnType type = event.getSpawnType();
        if (type == MobSpawnType.CHUNK_GENERATION
                || (type == MobSpawnType.NATURAL && !event.getLevel().getLevel().getServer().isSameThread())) {
            if (atccompat$reported.compareAndSet(false, true)) {
                LogUtils.getLogger().info("ATC compat: bypassed Isotope quiet-zone spawn veto during generation");
            }
            ci.cancel();
        }
    }
}
