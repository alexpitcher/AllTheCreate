package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;

/** Issue 125: hold every NTGL item in turn, so that its renderer is created and ticked while it is on screen. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        var items = BuiltInRegistries.ITEM.stream().filter(i -> BuiltInRegistries.ITEM.getKey(i).getNamespace().equals("ntgl")).toList();
        Probe.log("125 ntgl items " + items.size() + ": " + items.stream().map(i -> BuiltInRegistries.ITEM.getKey(i).getPath()).toList());
        List<Runnable> steps = new ArrayList<>();
        for (int round = 0; round < 3; round++) {
            for (var item : items) {
                steps.add(() -> server.execute(() -> server.getPlayerList().getPlayers().get(0)
                        .setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(item))));
            }
        }
        steps.add(() -> Probe.shot("ntgl-held-" + System.currentTimeMillis() / 1000));
        steps.add(() -> Probe.log("125 held " + items.size() * 3 + " in turn without a crash"));
        Probe.sequence(10, steps);
    }
}
