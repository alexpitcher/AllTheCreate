package uk.alexpitcher.atccompat.mixin;

import java.util.Map;

import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Create Frequency 0.7.2 marks {@code CLIENT_NAMES_CACHE} client-only, so NeoForge strips the field
 * on a dedicated server, but the class initialiser still assigns it and the mod fails with
 * NoSuchFieldError. Skip that one assignment. Listed under "server" in the mixin config, so a client
 * keeps the field and its value.
 */
@Mixin(targets = "dev.ripiters.create_frequency.common.network.FrequencyNetworkHandler", remap = false)
public class FrequencyNetworkHandlerMixin {
    @Redirect(
            method = "<clinit>",
            at = @At(value = "FIELD", opcode = Opcodes.PUTSTATIC,
                    target = "Ldev/ripiters/create_frequency/common/network/FrequencyNetworkHandler;CLIENT_NAMES_CACHE:Ljava/util/Map;"))
    private static void atccompat$skipStrippedField(Map<?, ?> cache) {
    }
}
