package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.ItemStack;

/** Issues 100 (jetpack flies in survival, keys listed in Controls) and 98 (reach after a data reload). */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var start = new double[1];
        List<Runnable> steps = new ArrayList<>();
        Runnable command = null;
        for (var key : mc.options.keyMappings) {
            if (key.getName().contains("route_overlay") || key.getName().contains("jetpack") || key.getName().contains("flightlib")) {
                Probe.log("100 control " + key.getName() + " [" + key.getCategory() + "] bound " + key.saveString());
            }
        }
        steps.add(() -> { mc.setScreen(null); run(server, "gamemode survival @p"); server.execute(() -> {
            var pack = new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse("create_jetpack:jetpack")));
            for (var id : BuiltInRegistries.DATA_COMPONENT_TYPE.keySet()) {
                if (id.getNamespace().equals("create") && id.getPath().contains("air")) {
                    @SuppressWarnings("unchecked")
                    var type = (net.minecraft.core.component.DataComponentType<Integer>) BuiltInRegistries.DATA_COMPONENT_TYPE.get(id);
                    pack.set(type, 900);
                    Probe.log("100 filled " + id);
                }
            }
            server.getPlayerList().getPlayers().get(0).setItemSlot(EquipmentSlot.CHEST, pack);
        }); });
        steps.add(() -> { });
        steps.add(() -> { start[0] = mc.player.getY(); mc.options.keyJump.setDown(true); });
        for (int i = 0; i < 3; i++) steps.add(() -> { });
        steps.add(() -> Probe.log("100 before turning the jetpack on, holding jump: height gained " + (mc.player.getY() - start[0])));
        steps.add(() -> { mc.options.keyJump.setDown(false); });
        steps.add(() -> { });
        steps.add(() -> toggle(mc, true));
        steps.add(() -> toggle(mc, false));
        steps.add(() -> { });
        steps.add(() -> { start[0] = mc.player.getY(); mc.options.keyJump.setDown(true); });
        for (int i = 0; i < 4; i++) steps.add(() -> { });
        steps.add(() -> {
            Probe.log("100 jetpack on, holding jump: height gained " + (mc.player.getY() - start[0]) + ", y speed " + mc.player.getDeltaMovement().y);
            Probe.shot("100-jetpack");
            mc.options.keyJump.setDown(false);
        });
        steps.add(() -> Probe.log("100 air left " + server.getPlayerList().getPlayers().get(0).getItemBySlot(EquipmentSlot.CHEST).saveOptional(server.registryAccess())));
        steps.add(() -> toggle(mc, true));
        steps.add(() -> toggle(mc, false));
        for (int i = 0; i < 5; i++) steps.add(() -> { });
        steps.add(() -> { run(server, "item replace entity @p armor.chest with air"); run(server, "gamemode creative @p"); });
        steps.add(() -> server.reloadResources(server.getPackRepository().getSelectedIds()));
        for (int i = 0; i < 20; i++) steps.add(() -> { });
        steps.add(() -> run(server, "item replace entity @p weapon.mainhand with createqol:shadow_radiance_axe"));
        steps.add(() -> { });
        steps.add(() -> Probe.log("98 after /reload, radiance axe reach " + mc.player.getAttributeValue(Attributes.BLOCK_INTERACTION_RANGE)
                + " / " + mc.player.getAttributeValue(Attributes.ENTITY_INTERACTION_RANGE)));
        steps.add(() -> { run(server, "item replace entity @p weapon.mainhand with air"); mc.setScreen(new net.minecraft.client.gui.screens.options.controls.KeyBindsScreen(null, mc.options)); });
        steps.add(() -> {
            var list = mc.screen.children().stream().filter(c -> c instanceof net.minecraft.client.gui.components.AbstractSelectionList<?>)
                    .map(c -> (net.minecraft.client.gui.components.AbstractSelectionList<?>) c).findFirst().orElse(null);
            if (list == null) return;
            for (int i = 0; i < list.children().size(); i++) {
                Object entry = list.children().get(i);
                var narration = ((net.minecraft.client.gui.components.events.ContainerEventHandler) entry).children().stream()
                        .map(w -> w instanceof net.minecraft.client.gui.components.AbstractWidget a ? a.getMessage().getString() : "").toList();
                if (narration.toString().contains("R") && entry.getClass().getSimpleName().contains("Key")) {
                    for (var f : entry.getClass().getDeclaredFields()) {
                        try {
                            f.setAccessible(true);
                            if (f.get(entry) instanceof KeyMapping key && key.getName().contains("route_overlay")) {
                                list.setScrollAmount(Math.max(0, i * 20 - 100));
                                return;
                            }
                        } catch (ReflectiveOperationException ignored) {
                        }
                    }
                }
            }
        });
        steps.add(() -> Probe.shot("100-controls"));
        steps.add(() -> mc.setScreen(null));
        Probe.sequence(10, steps);
    }

    private static void toggle(Minecraft mc, boolean down) {
        for (var key : mc.options.keyMappings) {
            if (key.getName().equals("key.jetpack.toggle_active.description")) key.setDown(down);
        }
    }

    private static void run(net.minecraft.server.MinecraftServer server, String command) {
        server.execute(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), command.replace("@p", "@a")));
    }
}
