package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.mojang.blaze3d.systems.RenderSystem;
import net.minecraft.Util;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Unique;
import uk.alexpitcher.atccompat.DownloadLink;

/**
 * Create Harmonics asked GitHub for the FFmpeg link on the thread that draws the game, and a dropped connection
 * crashed it from a button on the menu. The lookup now runs on a worker thread for that thread, and a failure is
 * reported as the mod's own "no link" error, which it already writes into its instructions file.
 */
@Pseudo
@Mixin(targets = "me.mochibit.createharmonics.audio.bin.FFMPEGProvider", remap = false)
public class HarmonicsFfmpegLinkMixin {
    @Unique private static final DownloadLink atccompat$LINK = new DownloadLink(Util.ioPool(), 30_000, 3);

    @WrapMethod(method = "getDownloadUrl()Ljava/lang/String;")
    private String atccompat$lookUpSafely(Operation<String> original) {
        // On a Mac nothing is looked up, and the mod's own message about Apple silicon must stay as it is.
        if (Util.getPlatform() == Util.OS.OSX) {
            return original.call();
        }
        try {
            return atccompat$LINK.get(original::call, RenderSystem.isOnRenderThread());
        } catch (DownloadLink.Missing missing) {
            throw atccompat$unavailable(missing.getMessage());
        }
    }

    /** Throws the mod's checked exception, which Kotlin code catches without declaring it. */
    @Unique
    private static RuntimeException atccompat$unavailable(String message) {
        try {
            Throwable error = (Throwable) Class
                    .forName("me.mochibit.createharmonics.audio.bin.LibraryDownloadUrlUnavailable")
                    .getConstructor(String.class).newInstance(message);
            return HarmonicsFfmpegLinkMixin.<RuntimeException>atccompat$sneaky(error);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Create Harmonics no longer has its link error; review this fix", e);
        }
    }

    @Unique
    @SuppressWarnings("unchecked")
    private static <T extends Throwable> T atccompat$sneaky(Throwable error) throws T {
        throw (T) error;
    }
}
