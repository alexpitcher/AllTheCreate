package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import java.io.IOException;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * On a first start Millénaire writes about 3800 files on the world's thread. Before each one it asks Windows for the
 * real path of the file's folder and of the content folder, to keep links from leading outside it. That stopped the
 * server for about 18 seconds. Each folder is now asked about once per deployment.
 */
@Pseudo
@Mixin(targets = "org.millenaire.content.NativeContentDeployer", remap = false)
public abstract class MillenaireDeployPathsMixin {
    @Unique
    private static final Map<Path, Path> atccompat$REAL = new HashMap<>();

    @WrapOperation(method = "deployFile", at = @At(value = "INVOKE",
            target = "Ljava/nio/file/Path;toRealPath([Ljava/nio/file/LinkOption;)Ljava/nio/file/Path;"))
    private static Path atccompat$realPathOnce(Path path, LinkOption[] options, Operation<Path> original) throws IOException {
        if (options.length != 0) {
            return original.call(path, options);
        }
        Path real = atccompat$REAL.get(path);
        if (real == null) {
            real = original.call(path, options);
            atccompat$REAL.put(path, real);
        }
        return real;
    }

    /** A later deployment looks again, as the folders may have changed by then. */
    @Inject(method = "deployIfNeeded", at = {@At("HEAD"), @At("RETURN")})
    private static void atccompat$forgetPaths(CallbackInfo ci) {
        atccompat$REAL.clear();
    }
}
