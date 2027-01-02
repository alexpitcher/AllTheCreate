package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Create Connected reads every neighbour a kinetic block might connect to, and the server waited for those in chunks
 * that were still generating. Its code is itself a mixin into Create, so AtcMixinPlugin edits it after it is applied,
 * which is why this one has the lower priority of applying last.
 */
@Mixin(targets = "com.simibubi.create.content.kinetics.RotationPropagator", remap = false, priority = 1500)
public class ConnectionForwardingReadyMixin {
}
