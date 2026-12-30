package uk.alexpitcher.atccompat.mixin;

import java.util.Map;

import org.spongepowered.asm.mixin.Mixin;

/**
 * Create Frequency 0.7.2 marks {@code CLIENT_NAMES_CACHE} client-only, so NeoForge strips the field
 * on a dedicated server, but the class initialiser still assigns it and the mod fails with
 * NoSuchFieldError. Declaring the field again gives the initialiser somewhere to write. On a client
 * the mod's own field is already there and is kept.
 */
@Mixin(targets = "dev.ripiters.create_frequency.common.network.FrequencyNetworkHandler", remap = false)
public class FrequencyNetworkHandlerMixin {
    private static Map<?, ?> CLIENT_NAMES_CACHE;
}
