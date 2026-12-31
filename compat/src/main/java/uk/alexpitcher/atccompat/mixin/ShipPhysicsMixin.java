package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import uk.alexpitcher.atccompat.ShipTerrain;

/** See {@link ShipTicketsMixin}. Uses the pause that Sable has for its own command. */
@Mixin(targets = "dev.ryanhcode.sable.sublevel.system.SubLevelPhysicsSystem", remap = false)
abstract class ShipPhysicsMixin {
    @ModifyExpressionValue(method = "tick", at = @At(value = "FIELD",
            target = "Ldev/ryanhcode/sable/sublevel/system/SubLevelPhysicsSystem;paused:Z"))
    private boolean atccompat$holdShips(boolean paused) {
        return !ShipTerrain.isComplete() || paused;
    }
}
