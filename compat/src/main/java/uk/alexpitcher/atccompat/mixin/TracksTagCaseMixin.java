package uk.alexpitcher.atccompat.mixin;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonPrimitive;
import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import net.minecraft.tags.TagLoader;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Tracks names its own blocks "Tracks:..." in three tag files. One invalid name discards the whole file, and a
 * datapack cannot replace a broken file, so correct the name as the file is read. Two of those blocks are never
 * registered, and a required entry for a missing block discards the whole tag, so make each one optional.
 */
@Mixin(TagLoader.class)
public class TracksTagCaseMixin {
    @ModifyExpressionValue(method = "load", at = @At(value = "INVOKE",
            target = "Lcom/google/gson/JsonParser;parseReader(Ljava/io/Reader;)Lcom/google/gson/JsonElement;"))
    private JsonElement atccompat$lowerTracksNamespace(JsonElement file) {
        if (file.isJsonObject() && file.getAsJsonObject().get("values") instanceof JsonArray values) {
            for (int i = 0; i < values.size(); i++) {
                if (values.get(i) instanceof JsonPrimitive value && value.getAsString().startsWith("Tracks:")) {
                    JsonObject optional = new JsonObject();
                    optional.addProperty("id", "tracks:" + value.getAsString().substring("Tracks:".length()));
                    optional.addProperty("required", false);
                    values.set(i, optional);
                }
            }
        }
        return file;
    }
}
