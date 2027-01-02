package checks;

import java.nio.file.Files;
import java.util.ArrayList;
import java.util.function.Consumer;

import com.google.gson.JsonParser;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.client.sounds.JOrbisAudioStream;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.fml.ModList;

/** Issue 97: every sound in the repaired sounds.json files is registered, and its audio file decodes. Not heard. */
public class Step implements Consumer<Minecraft> {
    @Override
    public void accept(Minecraft mc) {
        var root = ModList.get().getModFileById("atccompat").getFile().findResource("resourcepacks");
        var broken = new ArrayList<String>();
        var checked = new java.util.HashSet<ResourceLocation>();
        int events = 0, unregistered = 0;
        try (var walk = Files.walk(root)) {
            for (var file : walk.filter(p -> p.getFileName().toString().equals("sounds.json")).toList()) {
                String namespace = file.getParent().getFileName().toString();
                var json = JsonParser.parseString(Files.readString(file)).getAsJsonObject();
                for (var event : json.entrySet()) {
                    events++;
                    if (mc.getSoundManager().getSoundEvent(ResourceLocation.fromNamespaceAndPath(namespace, event.getKey())) == null) {
                        unregistered++;
                        broken.add("no event " + namespace + ":" + event.getKey());
                    }
                    for (var sound : event.getValue().getAsJsonObject().getAsJsonArray("sounds")) {
                        if (sound.isJsonObject() && sound.getAsJsonObject().has("type")
                                && sound.getAsJsonObject().get("type").getAsString().equals("event")) {
                            continue;
                        }
                        String name = sound.isJsonObject() ? sound.getAsJsonObject().get("name").getAsString() : sound.getAsString();
                        var id = ResourceLocation.parse(name);
                        var path = ResourceLocation.fromNamespaceAndPath(id.getNamespace(), "sounds/" + id.getPath() + ".ogg");
                        if (!checked.add(path)) {
                            continue;
                        }
                        var resource = mc.getResourceManager().getResource(path);
                        if (resource.isEmpty()) {
                            broken.add("no file " + path + " for " + namespace + ":" + event.getKey());
                            continue;
                        }
                        try (var stream = new JOrbisAudioStream(resource.get().open())) {
                            if (stream.read(4096).remaining() == 0) {
                                broken.add("silent " + path);
                            }
                        } catch (Exception failure) {
                            broken.add(path + " " + failure);
                        }
                    }
                }
            }
        } catch (Exception failure) {
            throw new IllegalStateException(failure);
        }
        Probe.log("97 events " + events + " (unregistered " + unregistered + "), audio files decoded " + checked.size()
                + ", problems " + broken.size());
        broken.stream().limit(30).forEach(b -> Probe.log("  " + b));
    }
}
