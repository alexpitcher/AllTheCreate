package uk.alexpitcher.atccompat;

import net.minecraft.client.KeyMapping;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;

/** Registers Create Railways Navigator's key when NeoForge asks for keys, before the saved bindings are read. */
public final class NavigatorKeys {
    private NavigatorKeys() {
    }

    public static void register(RegisterKeyMappingsEvent event) {
        try {
            event.register((KeyMapping) Class.forName("de.mrjulsen.crn.client.input.ModKeys")
                    .getField("KEY_OVERLAY_SETTINGS").get(null));
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Create Railways Navigator no longer has its key; review this fix", e);
        }
    }
}
