package uk.alexpitcher.atccompat.mixin;

import com.google.gson.JsonObject;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.Coerce;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Better Lib 1.0.111 ships one villager file that is entirely commented out. Gson reads it as null, and the
 * NullPointerException stops every JSON villager profession after it from registering.
 */
@Pseudo
@Mixin(targets = "com.reggarf.mods.better_lib.villagers.json.JsonVillagerLoader", remap = false)
public class JsonVillagerLoaderMixin {
    @Inject(method = "load", at = @At("HEAD"), cancellable = true)
    private static void atccompat$skipEmptyFile(@Coerce Object library, JsonObject json, CallbackInfoReturnable<Object> result) {
        if (json == null) {
            result.setReturnValue(library);
        }
    }
}
