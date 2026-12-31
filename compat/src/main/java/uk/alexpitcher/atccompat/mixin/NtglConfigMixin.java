package uk.alexpitcher.atccompat.mixin;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Predicate;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import net.minecraft.core.Registry;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.Resource;
import net.minecraft.server.packs.resources.ResourceManager;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * NTGL 3.2.0 looks for each item's settings by listing its folder in every mod and datapack again, once per
 * item. With 400 mods that kept a server busy for about 35 seconds at every start and every /reload. The folder
 * is the same for a whole pass, so it is listed once and each item's files are picked from that list.
 */
@Mixin(targets = "com.nukateam.ntgl.modules.datapack.ConfigUtils", remap = false)
public class NtglConfigMixin {
    /** The folder's JSON files during one pass. Several passes can run at once, each on a single thread. */
    @Unique
    private static final ThreadLocal<Map<ResourceLocation, Resource>> atccompat$files = new ThreadLocal<>();

    @WrapMethod(method = "getConfigMap")
    private static Map<?, ?> atccompat$onePass(ResourceManager manager, Registry<?> registry, Predicate<?> filter,
            Class<?> type, String folder, Operation<Map<?, ?>> original) {
        try {
            return original.call(manager, registry, filter, type, folder);
        } finally {
            atccompat$files.remove();
        }
    }

    @Redirect(method = "getJsonResources", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/server/packs/resources/ResourceManager;listResources(Ljava/lang/String;Ljava/util/function/Predicate;)Ljava/util/Map;"))
    private static Map<ResourceLocation, Resource> atccompat$listOnce(ResourceManager manager, String folder,
            Predicate<ResourceLocation> wanted) {
        Map<ResourceLocation, Resource> files = atccompat$files.get();
        if (files == null) {
            files = manager.listResources(folder, file -> file.getPath().endsWith(".json"));
            atccompat$files.set(files);
        }
        // Keeps the listing's order, which decides between two files for the same item.
        Map<ResourceLocation, Resource> found = new LinkedHashMap<>();
        files.forEach((file, resource) -> {
            if (wanted.test(file)) {
                found.put(file, resource);
            }
        });
        return found;
    }
}
