package uk.alexpitcher.atccompat;

import java.lang.reflect.Field;
import java.lang.reflect.Modifier;

import com.mojang.logging.LogUtils;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLEnvironment;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;

/**
 * Autonomous Colonies registers the channel that fills its shop screen on the client only, but as required.
 * A dedicated server without it refuses every player, and could not open the shop. Register it there too.
 */
final class ColonyShopChannel {
    private static final String MOD = "autonomouscolonies";
    private static final String NETWORK = "com.shadow.autonomouscolonies.ColonyBucksNetwork";

    private ColonyShopChannel() {
    }

    static void register(RegisterPayloadHandlersEvent event) {
        // Another version may register it itself, and NeoForge stops the game if a channel is registered twice.
        boolean affected = FMLEnvironment.dist.isDedicatedServer() && ModList.get().getModContainerById(MOD)
                .filter(mod -> mod.getModInfo().getVersion().toString().equals("0.4.4")).isPresent();
        if (!affected) {
            return;
        }
        try {
            register(event, Class.forName(NETWORK + "$ShopData"));
        } catch (ReflectiveOperationException e) {
            LogUtils.getLogger().error("ATC compat: could not register the colony shop channel, so players cannot join", e);
        }
    }

    @SuppressWarnings("unchecked")
    private static <T extends CustomPacketPayload> void register(RegisterPayloadHandlersEvent event, Class<?> payload)
            throws ReflectiveOperationException {
        var type = (CustomPacketPayload.Type<T>) constant(payload, CustomPacketPayload.Type.class);
        var codec = (StreamCodec<RegistryFriendlyByteBuf, T>) constant(payload, StreamCodec.class);
        event.registrar("1").playToClient(type, codec, (data, context) -> { });
        LogUtils.getLogger().info("ATC compat: registered channel {} on the server", type.id());
    }

    private static Object constant(Class<?> owner, Class<?> kind) throws ReflectiveOperationException {
        for (Field field : owner.getDeclaredFields()) {
            if (Modifier.isStatic(field.getModifiers()) && kind.isAssignableFrom(field.getType())) {
                field.setAccessible(true);
                return field.get(null);
            }
        }
        throw new NoSuchFieldException(owner.getName() + " has no " + kind.getSimpleName());
    }
}
