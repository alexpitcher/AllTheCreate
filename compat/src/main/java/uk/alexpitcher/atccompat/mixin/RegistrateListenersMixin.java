package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Mark the Registrate class for the bytecode fix in AtcMixinPlugin. The lock must cover HEAD
 * injectors from other mods, not just the original body of addModListener.
 */
@Mixin(targets = "com.tterrag.registrate.util.OneTimeEventReceiver", remap = false)
public class RegistrateListenersMixin {
}
