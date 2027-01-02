package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Path;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.FirstRead;

/**
 * Millénaire writes about 4000 content files in a new game folder and then loads them on the world's thread, which
 * held up the first start for over 20 seconds. They are now opened in parallel first. This only reads them.
 */
@Pseudo
@Mixin(targets = "org.millenaire.content.NativeContentDeployer", remap = false)
public abstract class ContentFirstReadMixin {
    @Inject(method = "deployIfNeeded()V", at = @At("RETURN"))
    private static void atccompat$firstRead(CallbackInfo info) {
        try {
            Class<?> content = Class.forName("org.millenaire.content.ContentDirectoryManager");
            if (!(boolean) content.getMethod("isInitialized").invoke(null)) {
                return;
            }
            long began = System.nanoTime();
            int files = FirstRead.of((Path) content.getMethod("getStandardDir").invoke(null));
            LogUtils.getLogger().info("ATC compat: opened {} Mill\u00e9naire files in {} ms", files, (System.nanoTime() - began) / 1_000_000);
        } catch (IOException | UncheckedIOException e) {
            LogUtils.getLogger().warn("ATC compat: could not open Mill\u00e9naire's files ahead of loading: {}", e.toString());
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Mill\u00e9naire's content folder has changed; review this fix", e);
        }
    }
}
