package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;

/** Issue 136: a hull of shipping containers and other repaired blocks, assembled in three dimensions, and its mass. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        Probe.log("catwalks " + BuiltInRegistries.BLOCK.keySet().stream().map(Object::toString).filter(k -> k.contains("catwalk")).limit(8).toList());
        List<Runnable> steps = new ArrayList<>();
        var dimensions = new ArrayList<ResourceKey<Level>>(List.of(Level.OVERWORLD, Level.NETHER, Level.END));
        int x = mc.player.blockPosition().getX() - 30, z = mc.player.blockPosition().getZ();
        for (var dimension : dimensions) {
            steps.add(() -> server.submit(() -> build(server.getLevel(dimension), dimension, x, z)).join());
            steps.add(() -> { });
            steps.add(() -> server.submit(() -> report(server.getLevel(dimension), dimension)).join());
        }
        steps.add(() -> { });
        steps.add(() -> server.submit(() -> report(server.overworld(), Level.OVERWORLD)).join());
        Probe.sequence(30, steps);
    }

    private static void build(ServerLevel level, ResourceKey<Level> dimension, int x, int z) {
        level.setChunkForced(x >> 4, z >> 4, true);
        level.getChunk(x >> 4, z >> 4);
        var at = new BlockPos(x, 100, z);
        var blocks = new ArrayList<net.minecraft.world.level.block.Block>();
        BuiltInRegistries.BLOCK.getTag(net.minecraft.tags.TagKey.create(net.minecraft.core.registries.Registries.BLOCK,
                net.minecraft.resources.ResourceLocation.parse("createdeco:shipping_containers")))
                .ifPresent(tag -> tag.forEach(h -> blocks.add(h.value())));
        int containers = blocks.size();
        blocks.add(BuiltInRegistries.BLOCK.get(net.minecraft.resources.ResourceLocation.parse("dndecor:white_stone_metal")));
        // a floor under it so the assembled hull has something to rest on
        for (int dx = -2; dx < blocks.size() + 2; dx++) for (int dz = -3; dz <= 3; dz++) {
            level.setBlockAndUpdate(new BlockPos(x + dx, 96, z + dz), Blocks.STONE.defaultBlockState());
            for (int dy = 97; dy <= 103; dy++) level.setBlockAndUpdate(new BlockPos(x + dx, dy, z + dz), Blocks.AIR.defaultBlockState());
        }
        for (int i = 0; i < blocks.size(); i++) {
            level.setBlockAndUpdate(at.offset(i, 0, 0), blocks.get(i).defaultBlockState());
        }
        Probe.log("136 " + dimension.location() + ": " + containers + " shipping containers in the tag, plus white_stone_metal");
        var source = level.getServer().createCommandSourceStack().withLevel(level);
        level.getServer().getCommands().performPrefixedCommand(source, "sable assemble area " + x + " 100 " + z + " "
                + (x + blocks.size() - 1) + " 100 " + z);
    }

    static void report(ServerLevel level, ResourceKey<Level> dimension) {
        try {
            Class<?> type = Class.forName("dev.ryanhcode.sable.api.sublevel.SubLevelContainer");
            Object container = java.util.Arrays.stream(type.getMethods()).filter(m -> m.getName().equals("getContainer")
                    && m.getParameterTypes()[0].isInstance(level)).findFirst().orElseThrow().invoke(null, level);
            int n = 0;
            for (Object sub : (Iterable<?>) container.getClass().getMethod("getAllSubLevels").invoke(container)) {
                Object tracker = sub.getClass().getMethod("getMassTracker").invoke(sub);
                Object pose = sub.getClass().getMethod("logicalPose").invoke(sub);
                Probe.log("136 " + dimension.location() + " sub level " + sub.getClass().getMethod("getUniqueId").invoke(sub) + " mass "
                        + tracker.getClass().getMethod("getMass").invoke(tracker) + " at " + pose.getClass().getMethod("position").invoke(pose));
                n++;
            }
            if (n == 0) Probe.log("136 " + dimension.location() + " no sub levels");
        } catch (Exception failure) {
            Probe.log("136 " + failure + " " + failure.getCause());
        }
    }
}
