package uk.alexpitcher.atctest;

import com.mojang.authlib.GameProfile;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.UUID;
import net.minecraft.commands.Commands;
import net.minecraft.network.Connection;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.network.registration.NetworkRegistry;

/** CI only, never shipped. Adds "atctest join", which puts a stand-in player at world spawn. */
@Mod("atctest")
@EventBusSubscriber(modid = "atctest")
public class AtcTest {
    @SubscribeEvent
    static void commands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atctest").requires(s -> s.hasPermission(4))
            .then(Commands.literal("join").executes(context -> {
                var server = context.getSource().getServer();
                var cookie = CommonListenerCookie.createInitial(new GameProfile(UUID.randomUUID(), "atctest"), false);
                var player = new ServerPlayer(server, server.overworld(), cookie.gameProfile(), cookie.clientInformation());
                var connection = new Connection(PacketFlow.SERVERBOUND);
                new EmbeddedChannel(connection);
                NetworkRegistry.configureMockConnection(connection);
                server.getPlayerList().placeNewPlayer(connection, player, cookie);
                context.getSource().sendSuccess(() -> Component.literal("Stand-in player joined at " + player.blockPosition()), false);
                return 1;
            })));
    }
}
