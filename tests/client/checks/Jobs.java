package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.npc.Villager;

/** Issue 140: unemployed villagers beside modded workstations take the job and offer trades. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var level = server.overworld();
        var villagers = new ArrayList<Villager>();
        var stations = new ArrayList<String>();
        var origin = new BlockPos(mc.player.blockPosition().getX() + 30, -60, mc.player.blockPosition().getZ() + 30);
        server.submit(() -> {
            level.setDayTime(3000);
            int i = 0;
            var seen = new java.util.HashSet<String>();
            for (var profession : BuiltInRegistries.VILLAGER_PROFESSION) {
                var id = BuiltInRegistries.VILLAGER_PROFESSION.getKey(profession);
                if (id.getNamespace().equals("minecraft") || !seen.add(id.getNamespace())) {
                    continue;
                }
                var poi = BuiltInRegistries.POINT_OF_INTEREST_TYPE.holders().filter(profession.heldJobSite()::test).findFirst();
                if (poi.isEmpty()) {
                    Probe.log("140 " + id + " has no workstation");
                    continue;
                }
                var state = poi.get().value().matchingStates().iterator().next();
                var at = origin.offset(i * 40, 0, 0);
                level.getChunk(at);
                level.setChunkForced(at.getX() >> 4, at.getZ() >> 4, true);
                level.setBlockAndUpdate(at, state);
                for (int dx = -2; dx <= 2; dx++) for (int dz = -2; dz <= 2; dz++) {
                    if (Math.abs(dx) == 2 || Math.abs(dz) == 2) {
                        level.setBlockAndUpdate(at.offset(dx, 0, dz), net.minecraft.world.level.block.Blocks.GLASS.defaultBlockState());
                        level.setBlockAndUpdate(at.offset(dx, 1, dz), net.minecraft.world.level.block.Blocks.GLASS.defaultBlockState());
                    }
                }
                var villager = net.minecraft.world.entity.EntityType.VILLAGER.create(level);
                villager.setPos(at.getX() + 1.5, at.getY(), at.getZ() + 0.5);
                level.addFreshEntity(villager);
                villagers.add(villager);
                stations.add(id + " at " + BuiltInRegistries.BLOCK.getKey(state.getBlock()));
                i++;
            }
        }).join();
        List<Runnable> steps = new ArrayList<>();
        for (int i = 0; i < 24; i++) steps.add(() -> { });
        steps.add(() -> server.submit(() -> {
            for (int i = 0; i < villagers.size(); i++) {
                var villager = villagers.get(i);
                var now = BuiltInRegistries.VILLAGER_PROFESSION.getKey(villager.getVillagerData().getProfession());
                Probe.log("140 " + stations.get(i) + ": villager is " + now + ", trades "
                        + (now.getPath().equals("none") ? 0 : villager.getOffers().size()));
                villager.discard();
            }
        }).join());
        Probe.sequence(25, steps);
    }
}
