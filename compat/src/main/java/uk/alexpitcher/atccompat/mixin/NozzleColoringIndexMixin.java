package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.util.Map;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import uk.alexpitcher.atccompat.ColoringIndexSnapshot;

/** Firefighting Additions 0.3.1 scans dye recipes into a private HashMap.
 * Its final Map.copyOf hit MapN.probe in a server freeze sample. Keep the
 * exact read-only lookup table, but avoid that second open-addressed index.
 */
@Mixin(targets = "com.mikoalopex.createfirefightingadd.integration.dragonsplus.NozzleColoringIndex", remap = false)
public class NozzleColoringIndexMixin {
    @Redirect(method = "rebuildIndex", at = @At(value = "INVOKE",
            target = "Ljava/util/Map;copyOf(Ljava/util/Map;)Ljava/util/Map;"))
    private static <K, V> Map<K, V> atccompat$snapshot(Map<K, V> source) {
        long start = System.nanoTime();
        Map<K, V> result = ColoringIndexSnapshot.copy(source);
        LogUtils.getLogger().info("ATC compat: nozzle coloring index snapshot {} entries in {} ms",
                result.size(), (System.nanoTime() - start) / 1_000_000.0);
        return result;
    }
}
