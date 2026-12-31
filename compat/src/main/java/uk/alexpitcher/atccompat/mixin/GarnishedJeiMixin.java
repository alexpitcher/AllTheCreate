package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Garnished 2.1.9.2 registers all its JEI categories in loadCategories and then again in registerCategories, which
 * calls it. JEI refuses the second time. AtcMixinPlugin removes the second call, because an injector would have to
 * name JEI's classes, which we do not compile against.
 */
@Mixin(targets = "net.dakotapride.garnished.registry.JEI.GarnishedJEI", remap = false)
public class GarnishedJeiMixin {
}
