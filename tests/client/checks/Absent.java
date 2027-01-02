package checks;

import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;

/** Issue 136: the selectors that were filtered out name blocks that really are not here. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var root = net.neoforged.fml.ModList.get().getModFileById("atccompat").getFile().findResource("datapacks", "recipe_fixes", "pack.mcmeta");
        try {
            var block = com.google.gson.JsonParser.parseString(java.nio.file.Files.readString(root)).getAsJsonObject()
                    .getAsJsonObject("filter").getAsJsonArray("block");
            for (var entry : block) {
                var path = entry.getAsJsonObject().get("path").getAsString();
                if (!path.contains("physics")) continue;
                var namespace = entry.getAsJsonObject().get("namespace").getAsString();
                var file = path.replace("\\", "").replaceAll("^\\^|\\$$", "").replace("physics_block_properties/", "").replace(".json", "");
                var id = ResourceLocation.tryParse(namespace.replaceAll("[\\^$\\\\]", "") + ":" + file);
                var resource = mc.getSingleplayerServer().getResourceManager().getResource(ResourceLocation.fromNamespaceAndPath(
                        id.getNamespace(), "physics_block_properties/" + file + ".json"));
                Probe.log("136 filtered " + id + ": block of that name exists " + BuiltInRegistries.BLOCK.containsKey(id)
                        + ", definition still loaded " + resource.isPresent());
            }
        } catch (Exception failure) {
            Probe.log("136 " + failure);
        }
        for (String id : new String[] {"copycats:copycat_catwalk", "gyro:removed_block_placeholder"}) {
            Probe.log("136 " + id + " exists " + BuiltInRegistries.BLOCK.containsKey(ResourceLocation.parse(id)));
        }
    }
}
