package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;

/** Issue 136: a small hot air ship with a shipping-container deck, and a plain iron control dropped from height. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var level = server.overworld();
        int x = mc.player.blockPosition().getX() + 10, z = mc.player.blockPosition().getZ() + 20;
        List<Runnable> steps = new ArrayList<>();
        steps.add(() -> server.submit(() -> {
            for (Object old : all(level)) {
                try { old.getClass().getMethod("markRemoved").invoke(old); } catch (Exception ignored) { }
            }
            for (int cx = (x - 8) >> 4; cx <= (x + 48) >> 4; cx++) for (int cz = (z - 8) >> 4; cz <= (z + 16) >> 4; cz++) {
                level.setChunkForced(cx, cz, true);
                level.getChunk(cx, cz);
            }
            var deck = block("createdeco:blue_shipping_container");
            var envelope = block("aeronautics:white_envelope");
            for (int dx = 0; dx < 11; dx++) for (int dz = 0; dz < 11; dz++) for (int dy = 0; dy < 11; dy++) {
                var at = new BlockPos(x + dx, -50 + dy, z + dz);
                boolean wall = dx == 0 || dx == 10 || dz == 0 || dz == 10 || dy == 10;
                level.setBlockAndUpdate(at, dy == 0 && (dx == 5 || dz == 5) ? deck.defaultBlockState() : wall ? envelope.defaultBlockState() : Blocks.AIR.defaultBlockState());
            }
            level.setBlockAndUpdate(new BlockPos(x + 5, -50, z + 5), Blocks.REDSTONE_BLOCK.defaultBlockState());
            level.setBlockAndUpdate(new BlockPos(x + 5, -49, z + 5), block("aeronautics:adjustable_burner").defaultBlockState());
            Probe.log("136 burner " + level.getBlockState(new BlockPos(x + 5, -49, z + 5)) + " " + level.getBlockEntity(new BlockPos(x + 5, -49, z + 5)).saveWithoutMetadata(level.registryAccess()));
            level.setBlockAndUpdate(new BlockPos(x + 45, 0, z), Blocks.IRON_BLOCK.defaultBlockState());
            var source = server.createCommandSourceStack();
            server.getCommands().performPrefixedCommand(source, "sable assemble area " + x + " -50 " + z + " " + (x + 10) + " -40 " + (z + 10));
            server.getCommands().performPrefixedCommand(source, "sable assemble area " + (x + 45) + " 0 " + z + " " + (x + 45) + " 0 " + z);
        }).join());
        for (int t = 0; t < 5; t++) {
            steps.add(() -> { });
            steps.add(() -> { });
            steps.add(() -> { });
            steps.add(() -> server.submit(() -> report(level)).join());
        }
        Probe.sequence(30, steps);
    }

    private static java.util.List<Object> all(net.minecraft.server.level.ServerLevel level) {
        var found = new java.util.ArrayList<Object>();
        try {
            Class<?> type = Class.forName("dev.ryanhcode.sable.api.sublevel.SubLevelContainer");
            Object container = java.util.Arrays.stream(type.getMethods()).filter(m -> m.getName().equals("getContainer")
                    && m.getParameterTypes()[0].isInstance(level)).findFirst().orElseThrow().invoke(null, level);
            for (Object sub : (Iterable<?>) container.getClass().getMethod("getAllSubLevels").invoke(container)) found.add(sub);
        } catch (Exception failure) {
            Probe.log("136 " + failure);
        }
        return found;
    }

    private static Block block(String id) {
        return BuiltInRegistries.BLOCK.get(net.minecraft.resources.ResourceLocation.parse(id));
    }

    private static void report(net.minecraft.server.level.ServerLevel level) {
        try {
            Class<?> type = Class.forName("dev.ryanhcode.sable.api.sublevel.SubLevelContainer");
            Object container = java.util.Arrays.stream(type.getMethods()).filter(m -> m.getName().equals("getContainer")
                    && m.getParameterTypes()[0].isInstance(level)).findFirst().orElseThrow().invoke(null, level);
            var line = new StringBuilder("136 t=" + level.getGameTime());
            for (Object sub : (Iterable<?>) container.getClass().getMethod("getAllSubLevels").invoke(container)) {
                Object tracker = sub.getClass().getMethod("getMassTracker").invoke(sub);
                Object pose = sub.getClass().getMethod("logicalPose").invoke(sub);
                line.append(" | ").append(sub.getClass().getMethod("getUniqueId").invoke(sub).toString(), 0, 4).append(" mass ")
                        .append(tracker.getClass().getMethod("getMass").invoke(tracker)).append(" y ")
                        .append(String.format("%.1f", ((org.joml.Vector3dc) pose.getClass().getMethod("position").invoke(pose)).y()));
            }
            Probe.log(line.toString());
        } catch (Exception failure) {
            Probe.log("136 " + failure + " " + failure.getCause());
        }
    }
}
