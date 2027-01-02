package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.TagKey;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.ItemStack;

/** Issues 98 (reach), 102 (door advancements, spawners) and 140 (villager professions) on the server. */
public class Step implements Consumer<Minecraft> {
    private ServerPlayer player;

    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        player = server.getPlayerList().getPlayers().get(0);
        var reach = new double[2];
        List<Runnable> steps = new ArrayList<>();
        for (String id : new String[] {"minecraft:air", "createqol:shadow_steel_sword", "createqol:shadow_steel_pickaxe",
                "createqol:shadow_radiance_axe", "minecraft:air"}) {
            steps.add(() -> server.execute(() -> player.setItemSlot(EquipmentSlot.MAINHAND,
                    new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse(id))))));
            steps.add(() -> Probe.log("98 holding " + id + ": block reach " + player.getAttributeValue(Attributes.BLOCK_INTERACTION_RANGE)
                    + ", entity reach " + player.getAttributeValue(Attributes.ENTITY_INTERACTION_RANGE)
                    + ", on the client " + mc.player.getAttributeValue(Attributes.BLOCK_INTERACTION_RANGE)
                    + " / " + mc.player.getAttributeValue(Attributes.ENTITY_INTERACTION_RANGE)));
        }
        for (String name : new String[] {"door_ingrediants", "doors", "incomplete_prototype_door"}) {
            steps.add(() -> server.execute(() -> {
                var holder = server.getAdvancements().get(ResourceLocation.parse("trainutilities:" + name));
                if (holder == null) {
                    Probe.log("102 advancement " + name + " MISSING");
                    return;
                }
                player.getAdvancements().revoke(holder, "0");
                var predicate = (net.minecraft.advancements.critereon.InventoryChangeTrigger.TriggerInstance)
                        holder.value().criteria().get("0").triggerInstance();
                var wanted = predicate.items().get(0);
                var item = BuiltInRegistries.ITEM.stream().filter(i -> wanted.test(new ItemStack(i))
                        && i != net.minecraft.world.item.Items.AIR).findFirst();
                Probe.log("102 " + name + " wants " + item.map(Object::toString).orElse("NOTHING"));
                item.ifPresent(i -> player.getInventory().add(new ItemStack(i)));
            }));
            steps.add(() -> { });
            steps.add(() -> {
                var holder = server.getAdvancements().get(ResourceLocation.parse("trainutilities:" + name));
                if (holder != null) {
                    Probe.log("102 " + name + " earned " + player.getAdvancements().getOrStartProgress(holder).isDone());
                }
            });
        }
        steps.add(() -> server.execute(() -> {
            try {
                professions(mc);
            } catch (Exception failure) {
                Probe.log("140 " + failure + " " + failure.getCause());
            }
        }));
        steps.add(() -> { });
        Probe.sequence(10, steps);
    }

    private void professions(Minecraft mc) throws Exception {
        var loader = Class.forName("com.reggarf.mods.better_lib.villagers.json.JsonVillagerLoader");
        var lib = Class.forName("com.reggarf.mods.better_lib.villagers.SimpleVillagerLib");
        var load = loader.getMethod("load", lib, com.google.gson.JsonObject.class);
        var make = java.util.Arrays.stream(lib.getDeclaredConstructors()).findFirst().orElseThrow();
        make.setAccessible(true);
        var args = java.util.Arrays.stream(make.getParameterTypes()).map(t -> t == String.class ? "atcfixture" : (Object) null).toArray();
        var library = make.newInstance(args);
        Probe.log("140 empty entry returns the library unchanged: " + (load.invoke(null, library, null) == library));
        var source = loader.getClassLoader().getResource("data/better_lib/villagers/andesite_worker.json");
        String text = new String(source.openStream().readAllBytes()).replaceAll("(?m)^//", "");
        var json = com.google.gson.JsonParser.parseString(text).getAsJsonObject();
        try {
            Probe.log("140 a valid entry after it: " + load.invoke(null, library, json));
        } catch (java.lang.reflect.InvocationTargetException refused) {
            Probe.log("140 valid entry after it parsed up to " + refused.getCause());
        }
        var level = mc.getSingleplayerServer().overworld();
        int professions = 0, trading = 0;
        var without = new ArrayList<String>();
        for (var profession : BuiltInRegistries.VILLAGER_PROFESSION) {
            var id = BuiltInRegistries.VILLAGER_PROFESSION.getKey(profession);
            if (id.getNamespace().equals("minecraft")) {
                continue;
            }
            professions++;
            var villager = net.minecraft.world.entity.EntityType.VILLAGER.create(level);
            villager.setPos(player.position());
            villager.setVillagerData(villager.getVillagerData().setProfession(profession).setLevel(1));
            try {
                int offers = villager.getOffers().size();
                if (offers > 0) {
                    trading++;
                } else {
                    without.add(id.toString());
                }
            } catch (RuntimeException broken) {
                without.add(id + " THROWS " + broken);
            }
        }
        Probe.log("140 modded professions " + professions + ", offering trades at level 1: " + trading + ", without " + without);
    }
}
