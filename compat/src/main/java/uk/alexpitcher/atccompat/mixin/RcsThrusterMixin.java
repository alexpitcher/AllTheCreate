package uk.alexpitcher.atccompat.mixin;

import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Create Propulsion 2.1's RCS thruster reads the redstone around it whenever one of its links leaves the
 * network, and that also happens while its chunk unloads. When the server is stopping, the chunk it asks for
 * never loads again, so a single placed thruster kept a server from ever shutting down.
 */
@Mixin(targets = "dev.propulsionteam.propulsionsimulated.content.thruster.rcs_thruster.RcsThrusterBlockEntity", remap = false)
public class RcsThrusterMixin {
    @Inject(method = "refreshPower", at = @At("HEAD"), cancellable = true)
    private void atccompat$notWhileUnloading(CallbackInfo ci) {
        BlockEntity thruster = (BlockEntity) (Object) this;
        Level level = thruster.getLevel();
        if (level == null || level.isClientSide) {
            return;
        }
        MinecraftServer server = level.getServer();
        if (!level.isLoaded(thruster.getBlockPos()) || server != null && (!server.isRunning() || server.isStopped())) {
            ci.cancel();
        }
    }
}
