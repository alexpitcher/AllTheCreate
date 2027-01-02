package atcprobe;

import java.io.PrintWriter;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

import mezz.jei.api.IModPlugin;
import mezz.jei.api.JeiPlugin;
import mezz.jei.api.runtime.IJeiRuntime;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.WorldOpenFlows;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.common.NeoForge;

/**
 * Test-only mod, never part of the pack. Opens a disposable flat world (default terrain while the work folder holds a file named normal-world) and runs each check jar dropped into
 * the folder named by -Datcprobe.dir, so a check can be changed without starting the game again.
 */
@Mod("atcprobe")
public class Probe {
    public static final Path DIR = Path.of(System.getProperty("atcprobe.dir", "atcprobe"));
    public static volatile IJeiRuntime jei;

    private static final List<BooleanSupplier> waiting = new ArrayList<>();
    private static PrintWriter log;
    private static String current;
    private boolean opened;
    private int idle, ticks, quiet;

    public Probe() {
        if (Boolean.getBoolean("atcprobe.enabled")) {
            NeoForge.EVENT_BUS.addListener(ClientTickEvent.Post.class, this::tick);
        }
    }

    @JeiPlugin
    public static class Jei implements IModPlugin {
        @Override
        public ResourceLocation getPluginUid() {
            return ResourceLocation.fromNamespaceAndPath("atcprobe", "jei");
        }

        @Override
        public void onRuntimeAvailable(IJeiRuntime runtime) {
            jei = runtime;
        }

        @Override
        public void onRuntimeUnavailable() {
            jei = null;
        }
    }

    public static void log(String line) {
        log.println(line);
        log.flush();
    }

    public static void shot(String name) {
        var mc = Minecraft.getInstance();
        Screenshot.grab(DIR.resolve("out").toFile(), name + ".png", mc.getMainRenderTarget(), c -> { });
    }

    /** Runs {@code step} each client tick until it returns true. */
    public static void until(BooleanSupplier step) {
        waiting.add(step);
    }

    /** Runs each action in turn, {@code gap} ticks apart, so that a screen has been drawn before the next one. */
    public static void sequence(int gap, List<Runnable> actions) {
        int[] left = {0, 0};
        until(() -> {
            if (left[1]-- > 0) {
                return false;
            }
            if (left[0] >= actions.size()) {
                return true;
            }
            actions.get(left[0]++).run();
            left[1] = gap;
            return false;
        });
    }

    private void tick(ClientTickEvent.Post event) {
        var mc = Minecraft.getInstance();
        // Any menu will do: a mod may show its own screen before or instead of the title screen.
        if (!opened && mc.level == null && mc.screen != null && mc.getOverlay() == null && ++idle > 100) {
            opened = true;
            System.out.println("atcprobe: opening the test world from " + mc.screen.getClass().getName());
            shot("start-screen");
            open(mc);
        }
        if (mc.level == null && ++quiet % 600 == 0) {
            System.out.println("atcprobe: no world yet, screen " + (mc.screen == null ? null : mc.screen.getClass().getName())
                    + ", overlay " + mc.getOverlay());
            shot("waiting");
        }
        if (current != null) {
            try {
                for (BooleanSupplier step : List.copyOf(waiting)) {
                    if (step.getAsBoolean()) {
                        waiting.remove(step);
                    }
                }
            } catch (Throwable failure) {
                failure.printStackTrace(log);
                waiting.clear();
            }
            if (waiting.isEmpty()) {
                log("DONE");
                log.close();
                current = null;
            }
        } else if (mc.level != null && jei != null && ++ticks % 20 == 0) {
            next();
        }
    }

    private static void open(Minecraft mc) {
        boolean normal = Files.exists(DIR.resolve("normal-world"));
        String name = normal ? "atc-normal" : "atc-verify";
        WorldOpenFlows flows = mc.createWorldOpenFlows();
        if (mc.getLevelSource().levelExists(name)) {
            flows.openWorld(name, () -> mc.setScreen(new TitleScreen()));
            return;
        }
        var settings = new LevelSettings(name, GameType.CREATIVE, false, normal ? Difficulty.NORMAL : Difficulty.PEACEFUL, true, new GameRules(),
                WorldDataConfiguration.DEFAULT);
        flows.createFreshLevel(name, settings, new WorldOptions(normal ? 20270102L : 1L, normal, false),
                access -> access.registryOrThrow(Registries.WORLD_PRESET)
                        .getHolderOrThrow(normal ? WorldPresets.NORMAL : WorldPresets.FLAT).value()
                        .createWorldDimensions(), mc.screen);
    }

    @SuppressWarnings("unchecked")
    private static void next() {
        try {
            Path cmd = DIR.resolve("cmd");
            Path jar;
            try (var files = Files.list(cmd)) {
                jar = files.filter(p -> p.toString().endsWith(".jar")).sorted().findFirst().orElse(null);
            }
            if (jar == null) {
                return;
            }
            current = jar.getFileName().toString().replace(".jar", "");
            Path done = DIR.resolve("out").resolve(jar.getFileName());
            Files.move(jar, done, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            log = new PrintWriter(Files.newBufferedWriter(DIR.resolve("out").resolve(current + ".log")));
            try {
                var loader = new URLClassLoader(new URL[] {done.toUri().toURL()}, Probe.class.getClassLoader());
                ((Consumer<Minecraft>) loader.loadClass("checks.Step").getConstructor().newInstance())
                        .accept(Minecraft.getInstance());
            } catch (Throwable failure) {
                failure.printStackTrace(log);
                waiting.clear();
            }
            if (waiting.isEmpty()) {
                log("DONE");
                log.close();
                current = null;
            }
        } catch (Exception failure) {
            failure.printStackTrace();
        }
    }
}
