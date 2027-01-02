package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;

/** Issue 176: press Create Harmonics' own library buttons with the network cut off (a dead proxy set from the check). */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        for (String key : new String[] {"http", "https"}) {
            System.setProperty(key + ".proxyHost", "127.0.0.1");
            System.setProperty(key + ".proxyPort", "9");
        }
        try {
            java.net.URI.create("https://github.com/").toURL().openConnection().getInputStream().close();
            Probe.log("176 not pressing anything: the network is not cut off");
            return;
        } catch (java.io.IOException expected) {
            Probe.log("176 network cut off: " + expected.getClass().getSimpleName() + " " + expected.getMessage());
        }
        List<Runnable> steps = new ArrayList<>();
        steps.add(() -> {
            try {
                mc.setScreen((Screen) Class.forName("me.mochibit.createharmonics.gui.LibraryDisclaimerScreen")
                        .getConstructor(Screen.class).newInstance((Screen) null));
            } catch (ReflectiveOperationException failure) {
                Probe.log(failure.toString());
            }
        });
        steps.add(() -> press(mc, "Install in Background"));
        for (int i = 0; i < 8; i++) steps.add(() -> { });
        steps.add(() -> { Probe.shot("176-after-background"); buttons(mc); });
        steps.add(() -> press(mc, "Install Missing Libraries"));
        for (int i = 0; i < 4; i++) steps.add(() -> { });
        steps.add(() -> { Probe.shot("176-after-retry"); buttons(mc); });
        for (int i = 0; i < 4; i++) steps.add(() -> { });
        steps.add(() -> { Probe.log("176 game still running"); System.clearProperty("https.proxyHost"); System.clearProperty("http.proxyHost"); });
        Probe.sequence(20, steps);
    }

    private static List<Button> found(Minecraft mc) {
        return mc.screen == null ? List.of() : mc.screen.children().stream().filter(c -> c instanceof Button).map(c -> (Button) c).toList();
    }

    private static void buttons(Minecraft mc) {
        Probe.log("176 screen " + (mc.screen == null ? null : mc.screen.getClass().getSimpleName()) + " buttons "
                + found(mc).stream().map(b -> b.getMessage().getString() + (b.active ? "" : " (off)")).toList());
    }

    private static void press(Minecraft mc, String label) {
        var button = found(mc).stream().filter(b -> b.active && b.getMessage().getString().contains(label)).findFirst();
        Probe.log("176 press " + label + ": " + (button.isPresent() ? "pressed" : "no such button"));
        // through the screen's own mouse handling, as a click does
        button.ifPresent(b -> mc.screen.mouseClicked(b.getX() + b.getWidth() / 2.0, b.getY() + b.getHeight() / 2.0, 0));
    }
}
