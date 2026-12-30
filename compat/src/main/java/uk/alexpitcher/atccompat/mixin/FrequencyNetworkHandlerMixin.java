package uk.alexpitcher.atccompat.mixin;

import java.util.Map;

import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Create Frequency 0.7.2 marks some static fields client-only, so NeoForge strips them on a dedicated
 * server, but the class initialiser still assigns them and the mod fails with NoSuchFieldError. Skip
 * those assignments. Listed under "server" in the mixin config, so a client keeps fields and values.
 */
@Mixin(targets = "dev.ripiters.create_frequency.common.network.FrequencyNetworkHandler", remap = false)
public class FrequencyNetworkHandlerMixin {
    @Redirect(
            method = "<clinit>",
            at = @At(value = "FIELD", opcode = Opcodes.PUTSTATIC,
                    target = "Ldev/ripiters/create_frequency/common/network/FrequencyNetworkHandler;CLIENT_NAMES_CACHE:Ljava/util/Map;"))
    private static void atccompat$skipNamesCache(Map<?, ?> cache) {
    }

    @Redirect(
            method = "<clinit>",
            at = @At(value = "FIELD", opcode = Opcodes.PUTSTATIC,
                    target = "Ldev/ripiters/create_frequency/common/network/FrequencyNetworkHandler;lastSyncRequest:J"))
    private static void atccompat$skipLastSyncRequest(long time) {
    }
}
