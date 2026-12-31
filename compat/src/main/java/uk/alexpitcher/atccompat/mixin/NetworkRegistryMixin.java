package uk.alexpitcher.atccompat.mixin;

import java.util.List;
import java.util.Optional;

import com.mojang.logging.LogUtils;
import net.minecraft.network.ConnectionProtocol;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.network.handling.IPayloadHandler;
import net.neoforged.neoforge.network.registration.NetworkRegistry;
import org.objectweb.asm.Type;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/**
 * Autonomous Colonies registers its shop screen's channel on the client only, but as required, so every
 * dedicated server refused every player. Treat the channel as optional: the connection then works without it.
 */
@Mixin(NetworkRegistry.class)
public class NetworkRegistryMixin {
    @Unique
    private static final String ATCCOMPAT$MOD = "autonomouscolonies";

    @ModifyVariable(method = "register", at = @At("HEAD"), argsOnly = true, ordinal = 0)
    private static boolean atccompat$optionalShopChannel(boolean value, CustomPacketPayload.Type<?> type,
            StreamCodec<?, ?> codec, IPayloadHandler<?> handler, List<ConnectionProtocol> protocols,
            Optional<PacketFlow> flow, String version, boolean optional) {
        if (value || !type.id().getNamespace().equals(ATCCOMPAT$MOD)) {
            return value;
        }
        List<String> payloads = ModList.get().getModFileById(ATCCOMPAT$MOD).getFile().getScanResult().getClasses().stream()
                .filter(c -> c.interfaces().contains(Type.getType(CustomPacketPayload.class)))
                .map(c -> c.clazz().getClassName()).toList();
        LogUtils.getLogger().info("ATC compat: channel {} is now optional (version {}, flow {}, payloads {})",
                type.id(), version, flow, payloads);
        return true;
    }
}
