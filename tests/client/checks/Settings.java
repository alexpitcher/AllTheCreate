package checks;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.world.entity.ai.attributes.Attributes;

/** Issues 98 (reach follows Create QOL's setting) and 100 (Better Advancements follows an edited setting). */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        Path config = mc.gameDirectory.toPath().resolve("config");
        List<Runnable> steps = new ArrayList<>();
        for (boolean reach : new boolean[] {false, true}) {
            steps.add(() -> edit(config.resolve("createqol-server.toml"), "(?m)^(\\s*)reach = \\w+", "$1reach = " + reach));
            wait(steps, 20);
            steps.add(() -> run(server, "item replace entity @a weapon.mainhand with createqol:shadow_radiance_axe"));
            wait(steps, 2);
            steps.add(() -> Probe.log("98 createqol reach = " + reach + ": block reach " + mc.player.getAttributeValue(Attributes.BLOCK_INTERACTION_RANGE)));
            steps.add(() -> run(server, "item replace entity @a weapon.mainhand with air"));
        }
        for (int scale : new int[] {50, 100}) {
            steps.add(() -> edit(config.resolve("betteradvancements-client.toml"), "(?m)^uiScaling = \\d+", "uiScaling = " + scale));
            wait(steps, 10);
            steps.add(() -> mc.setScreen(new net.minecraft.client.gui.screens.advancements.AdvancementsScreen(mc.getConnection().getAdvancements())));
            wait(steps, 3);
            steps.add(() -> {
                Probe.log("100 advancements screen " + mc.screen.getClass().getName() + " with uiScaling " + scale);
                Probe.shot("100-advancements-" + scale);
                try {
                    Class<?> values = Class.forName("betteradvancements.common.util.ConfigValues".replace("common.util", "neoforge.config"));
                    var spec = values.getDeclaredFields();
                    for (var field : spec) {
                        if (field.getName().toLowerCase().contains("scal")) {
                            field.setAccessible(true);
                            Object value = field.get(null);
                            Probe.log("100 " + field.getName() + " = " + (value instanceof java.util.function.Supplier<?> s ? s.get() : value));
                        }
                    }
                    for (var field : mc.screen.getClass().getDeclaredFields()) {
                        if (field.getName().toLowerCase().contains("scal") || field.getName().equals("zoom")) {
                            field.setAccessible(true);
                            Probe.log("100 screen " + field.getName() + " = " + field.get(field.getType().isPrimitive() ? mc.screen : mc.screen));
                        }
                    }
                } catch (ReflectiveOperationException failure) {
                    Probe.log("100 " + failure);
                }
            });
            steps.add(() -> mc.setScreen(null));
        }
        Probe.sequence(10, steps);
    }

    private static void wait(List<Runnable> steps, int count) {
        for (int i = 0; i < count; i++) steps.add(() -> { });
    }

    private static void edit(Path file, String pattern, String replacement) {
        try {
            Files.writeString(file, Files.readString(file).replaceAll(pattern, replacement));
        } catch (java.io.IOException failure) {
            Probe.log(failure.toString());
        }
    }

    private static void run(net.minecraft.server.MinecraftServer server, String command) {
        server.execute(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), command));
    }
}
