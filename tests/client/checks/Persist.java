package checks;

import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.world.level.Level;

/** Issue 136: after a restart, the assembled hulls and the airship are still there with the same mass. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var server = mc.getSingleplayerServer();
        server.submit(() -> {
            for (var dimension : java.util.List.of(Level.OVERWORLD, Level.NETHER, Level.END)) {
                var level = server.getLevel(dimension);
                try {
                    Class<?> type = Class.forName("dev.ryanhcode.sable.api.sublevel.SubLevelContainer");
                    Object container = java.util.Arrays.stream(type.getMethods()).filter(m -> m.getName().equals("getContainer")
                            && m.getParameterTypes()[0].isInstance(level)).findFirst().orElseThrow().invoke(null, level);
                    for (Object sub : (Iterable<?>) container.getClass().getMethod("getAllSubLevels").invoke(container)) {
                        Object tracker = sub.getClass().getMethod("getMassTracker").invoke(sub);
                        Object pose = sub.getClass().getMethod("logicalPose").invoke(sub);
                        Probe.log("136 " + dimension.location() + " " + sub.getClass().getMethod("getUniqueId").invoke(sub) + " mass "
                                + tracker.getClass().getMethod("getMass").invoke(tracker) + " at "
                                + pose.getClass().getMethod("position").invoke(pose));
                    }
                } catch (Exception failure) {
                    Probe.log("136 " + failure);
                }
            }
        }).join();
    }
}
