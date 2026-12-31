package uk.alexpitcher.atccompat.mixin;

import net.minecraft.server.level.ServerLevel;
import org.joml.Vector3dc;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Coerce;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.ShipTerrain;

/** See {@link ShipTerrain#mayPush}. */
@Mixin(targets = "dev.ryanhcode.sable.physics.impl.rapier.RapierPhysicsPipeline", remap = false)
abstract class ShipPushMixin {
    @Shadow @Final private ServerLevel level;

    @Inject(method = {"applyImpulse", "addLinearAndAngularVelocity"}, at = @At("HEAD"), cancellable = true)
    private void atccompat$push(@Coerce Object ship, Vector3dc first, Vector3dc second, CallbackInfo ci) {
        if (!ShipTerrain.mayPush(level, ship)) {
            ci.cancel();
        }
    }

    @Inject(method = "applyLinearAndAngularImpulse", at = @At("HEAD"), cancellable = true)
    private void atccompat$push(@Coerce Object ship, Vector3dc linear, Vector3dc angular, boolean wakeUp, CallbackInfo ci) {
        if (!ShipTerrain.mayPush(level, ship)) {
            ci.cancel();
        }
    }
}
