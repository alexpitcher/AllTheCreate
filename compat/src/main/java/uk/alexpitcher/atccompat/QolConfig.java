package uk.alexpitcher.atccompat;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import net.neoforged.neoforge.common.ModConfigSpec;

/** Whether Create Quality of Life's server config can be read yet. */
public final class QolConfig {
    private static Method server;
    private static Field specification;

    private QolConfig() {}

    public static boolean loaded() {
        try {
            if (server == null) {
                server = Class.forName("fr.iglee42.createqualityoflife.config.CreateQOLConfigs").getMethod("server");
            }
            Object config = server.invoke(null);
            if (config == null) {
                return false;
            }
            if (specification == null) {
                specification = config.getClass().getField("specification");
            }
            return specification.get(config) instanceof ModConfigSpec spec && spec.isLoaded();
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Create Quality of Life's config has changed; review this fix", e);
        }
    }
}
