package uk.alexpitcher.atccompat;

import com.mojang.logging.LogUtils;
import net.minecraft.client.Minecraft;
import net.minecraft.commands.Commands;
import net.minecraft.server.MinecraftServer;
import net.neoforged.fml.loading.FMLEnvironment;
import net.neoforged.fml.loading.FMLPaths;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import org.slf4j.Logger;

/** Lets {@link FreezeRecorder} watch the world, and the game window while the player is in one. */
final class Freezes {
    private static final Logger LOGGER = LogUtils.getLogger();
    private static final FreezeRecorder RECORDER = new FreezeRecorder(FMLPaths.GAMEDIR.get().resolve("logs/atccompat-freezes.log"),
            10_000_000, FreezeRecorder.Times.NORMAL, line -> LOGGER.warn("ATC compat: {}", line));

    private Freezes() {}

    static void register() {
        RECORDER.start();
        NeoForge.EVENT_BUS.addListener((ServerStartedEvent event) -> {
            MinecraftServer server = event.getServer();
            RECORDER.watch("world", server.getRunningThread(), server);
        });
        NeoForge.EVENT_BUS.addListener((ServerStoppingEvent event) -> RECORDER.forget("world"));
        if (FMLEnvironment.dist.isClient()) {
            Window.register();
        }
        if (Boolean.getBoolean("atccompat.testFreeze")) {
            NeoForge.EVENT_BUS.addListener(Freezes::testCommand);
        }
    }

    /** Only with the test flag, and only from the console. */
    private static void testCommand(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atccompat-test-freeze")
                .requires(source -> source.hasPermission(4) && source.getEntity() == null)
                .executes(context -> {
                    try {
                        Thread.sleep(8_000);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    return 1;
                }));
    }

    /** Apart, because a dedicated server does not have these classes. */
    private static final class Window {
        static void register() {
            NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingIn event) ->
                    RECORDER.watch("game window", Thread.currentThread(), Minecraft.getInstance()));
            NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut event) -> RECORDER.forget("game window"));
        }
    }
}
