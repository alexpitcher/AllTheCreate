package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Create Bionics 2.5.3 sets a client-only model pose when it creates its Organ robot, which stops a dedicated
 * server with NoClassDefFoundError. AtcMixinPlugin removes the assignment: a mixin that names the pose's class
 * could not be read on a server either.
 */
@Mixin(targets = "net.dshbwlto.createbionics.entity.custom.OrganEntity", remap = false)
public class OrganEntityMixin {
}
