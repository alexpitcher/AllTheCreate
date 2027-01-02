package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.phys.AABB;
import net.neoforged.neoforge.capabilities.Capabilities;

/** Issue 135: createbb's match in two powered mechanical crafters. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var level = server.overworld();
        var at = new BlockPos(mc.player.blockPosition().getX() - 8, 120, mc.player.blockPosition().getZ() - 18);
        java.util.function.BiConsumer<BlockPos, String> set = (p, state) -> server.getCommands().performPrefixedCommand(
                server.createCommandSourceStack().withSuppressedOutput(), "setblock " + p.getX() + " " + p.getY() + " " + p.getZ() + " " + state);
        java.util.function.Function<BlockPos, String> state = p -> {
            var tag = level.getBlockEntity(p).saveWithoutMetadata(level.registryAccess());
            var handler = level.getCapability(Capabilities.ItemHandler.BLOCK, p, null);
            return "speed " + tag.getFloat("Speed") + " holds " + (handler == null ? null : handler.getStackInSlot(0));
        };
        List<Runnable> steps = new ArrayList<>();
        steps.add(() -> server.submit(() -> {
            for (int x = -2; x <= 2; x++) for (int z = -2; z <= 2; z++) {
                level.setBlockAndUpdate(at.offset(x, -1, z), net.minecraft.world.level.block.Blocks.STONE.defaultBlockState());
                for (int y = 0; y <= 2; y++) level.setBlockAndUpdate(at.offset(x, y, z), net.minecraft.world.level.block.Blocks.AIR.defaultBlockState());
            }
            set.accept(at, "create:mechanical_crafter[facing=north,pointing=down]");
            set.accept(at.above(), "create:mechanical_crafter[facing=north,pointing=down]");
            set.accept(at.east(), "create:cogwheel[axis=z]");
            set.accept(at.east().south(), "create:creative_motor[facing=north]{ScrollValue:32}");
        }).join());
        steps.add(() -> { });
        steps.add(() -> server.submit(() -> {
            var items = server.getRecipeManager().byKey(ResourceLocation.parse("createbb:match")).orElseThrow().value().getIngredients();
            var top = level.getCapability(Capabilities.ItemHandler.BLOCK, at.above(), null);
            var bottom = level.getCapability(Capabilities.ItemHandler.BLOCK, at, null);
            top.insertItem(0, items.get(0).getItems()[0].copyWithCount(1), false);
            bottom.insertItem(0, items.get(1).getItems()[0].copyWithCount(1), false);
            Probe.log("135 crafters loaded: top " + state.apply(at.above()) + ", bottom " + state.apply(at));
        }).join());
        steps.add(() -> server.submit(() -> set.accept(at.west(), "minecraft:redstone_block")).join());
        for (int i = 0; i < 8; i++) steps.add(() -> { });
        steps.add(() -> server.submit(() -> {
            var found = new ArrayList<String>();
            level.getEntitiesOfClass(ItemEntity.class, new AABB(at).inflate(3)).forEach(e -> found.add("dropped " + e.getItem()));
            Probe.log("135 mechanical crafting " + found + ", top " + state.apply(at.above()) + ", bottom " + state.apply(at));
        }).join());
        Probe.sequence(20, steps);
    }
}
