package uk.alexpitcher.atccompat.mixin;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Create Frequency 0.7.2 registers its config screen on a dedicated server too, which loads a client
 * class and fails. Marks the class for {@code AtcMixinPlugin}, which removes that registration.
 * Listed under "server" in the mixin config, so a client keeps its config screen.
 */
@Mixin(targets = "dev.ripiters.create_frequency.CreateFrequency", remap = false)
public class FrequencyEntryMixin {
}
