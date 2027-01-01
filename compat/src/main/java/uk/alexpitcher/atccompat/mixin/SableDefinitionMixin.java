package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import net.minecraft.server.MinecraftServer;
import net.neoforged.neoforge.server.ServerLifecycleHooks;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.PhysicsDefinitionPass;

/**
 * Sable 2.0.7 calls applyAll from every server sublevel-container initialization.
 * The loader uses only the global BLOCK registry/tag sets and writes the same
 * properties onto the same BlockState objects, independent of dimension.
 * Repeat on each datapack reload or a new integrated/dedicated server; do not
 * change any definitions or cache across servers.
 */
@Mixin(targets = "dev.ryanhcode.sable.physics.config.block_properties.PhysicsBlockPropertiesDefinitionLoader", remap = false)
public abstract class SableDefinitionMixin {
    @Unique private final PhysicsDefinitionPass atccompat$passes = new PhysicsDefinitionPass();
    @Unique private final ThreadLocal<Object> atccompat$pass = new ThreadLocal<>();
    @Unique private boolean atccompat$reported;

    @Inject(method = "apply(Ljava/util/Map;Lnet/minecraft/server/packs/resources/ResourceManager;Lnet/minecraft/util/profiling/ProfilerFiller;)V",
            at = @At("HEAD"))
    private void atccompat$invalidate(CallbackInfo ci) {
        atccompat$passes.invalidate();
        atccompat$reported = false;
    }

    @Inject(method = "applyAll()V", at = @At("HEAD"), cancellable = true)
    private void atccompat$begin(CallbackInfo ci) {
        atccompat$pass.remove();
        MinecraftServer server = ServerLifecycleHooks.getCurrentServer();
        // If lifecycle or threading is unexpected, run upstream as-is.
        if (server == null || !server.isSameThread()) {
            return;
        }
        Object pass = atccompat$passes.begin(server);
        if (pass == null) {
            if (!atccompat$reported) {
                atccompat$reported = true;
                LogUtils.getLogger().info("ATC compat: reused Sable global physics definitions for another dimension");
            }
            ci.cancel();
            return;
        }
        atccompat$pass.set(pass);
    }

    @Inject(method = "applyAll()V", at = @At("RETURN"))
    private void atccompat$complete(CallbackInfo ci) {
        Object pass = atccompat$pass.get();
        atccompat$pass.remove();
        if (pass != null) {
            atccompat$passes.complete(ServerLifecycleHooks.getCurrentServer(), pass);
        }
    }
}
