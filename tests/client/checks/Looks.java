package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;

/** A wall of blocks whose look depends on their neighbours or on custom models, and a screenshot of it. */
public class Step implements Consumer<Minecraft> {
    private static final String[] BLOCKS = {
        "minecraft:glass", "create:framed_glass", "create:andesite_casing", "create:brass_casing",
        "create:copper_casing", "create:horizontal_framed_glass_pane", "minecraft:iron_bars", "create:metal_girder",
        "quark:framed_glass", "create:cut_deepslate_window", "create:oak_window", "minecraft:oak_fence",
        "create:fluid_tank", "create:item_vault", "supplementaries:checker_block", "quark:tiny_potato"};

    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var at = mc.player.blockPosition();
        int x = 200, y = 120, z = 200;
        List<String> commands = new ArrayList<>(List.of("time set noon", "weather clear", "gamemode creative @a",
                "fill " + (x - 14) + " " + (y - 2) + " " + (z - 14) + " " + (x + 18) + " " + (y + 12) + " " + (z + 8) + " air",
                "setblock " + x + " " + (y + 1) + " " + z + " barrier", "tp @a " + x + " " + (y + 2) + " " + z + " 180 5"));
        for (int i = 0; i < BLOCKS.length; i++) {
            int bx = x - 13 + (i % 8) * 4, by = y + (i / 8 == 0 ? 4 : 0), bz = z - 12;
            commands.add("fill " + bx + " " + by + " " + bz + " " + (bx + 2) + " " + (by + 2) + " " + bz + " " + BLOCKS[i]);
        }
        mc.options.hideGui = true;
        mc.options.setCameraType(net.minecraft.client.CameraType.FIRST_PERSON);
        server.execute(() -> {
            var source = server.createCommandSourceStack().withSuppressedOutput();
            commands.forEach(c -> server.getCommands().performPrefixedCommand(source, c));
        });
        List<Runnable> steps = new ArrayList<>();
        steps.add(() -> { mc.player.getAbilities().flying = true; });
        for (int i = 0; i < 10; i++) steps.add(() -> { });
        steps.add(() -> Probe.shot("looks-" + System.currentTimeMillis() / 1000));
        steps.add(() -> { mc.options.hideGui = false; Probe.log("shot from " + mc.player.blockPosition()); });
        Probe.sequence(20, steps);
    }
}
