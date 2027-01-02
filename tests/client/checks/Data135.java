package checks;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Consumer;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import atcprobe.Probe;
import checks.lib.Jei;
import net.minecraft.client.Minecraft;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.tags.TagKey;
import net.neoforged.fml.ModList;

/**
 * Issue 135: every recipe and tag atccompat repairs, against the running game. A recipe must be loaded and shown by
 * JEI exactly when its conditions hold; a tag must hold every entry that exists; a recipe that is switched off
 * must still name something that does not exist.
 */
public class Step implements Consumer<Minecraft> {
    private static final List<String> PACKS = List.of("data_errors", "recipe_fixes", "block_fixes", "tracks_fixes");
    private MinecraftServer server;

    @Override
    public void accept(Minecraft mc) {
        server = mc.getSingleplayerServer();
        var listed = Jei.listed();
        server.submit(() -> {
            try {
                recipes(listed);
                tags();
            } catch (Exception failure) {
                throw new IllegalStateException(failure);
            }
        }).join();
    }

    private static JsonObject json(Path path) throws Exception {
        try (var in = new BufferedReader(new InputStreamReader(Files.newInputStream(path), StandardCharsets.UTF_8))) {
            return JsonParser.parseReader(in).getAsJsonObject();
        }
    }

    private static Path root() {
        return ModList.get().getModFileById("atccompat").getFile().findResource("datapacks");
    }

    /** "ns/folder.../file.json" under data, split into the id the game gives it. */
    private static ResourceLocation id(Path data, Path file, int skip) {
        var parts = new ArrayList<String>();
        data.relativize(file).forEach(p -> parts.add(p.toString()));
        String path = String.join("/", parts.subList(skip, parts.size()));
        return ResourceLocation.fromNamespaceAndPath(parts.get(0), path.substring(0, path.length() - 5));
    }

    private static List<Path> files(Path data, String kind) throws Exception {
        if (!Files.isDirectory(data)) {
            return List.of();
        }
        try (var walk = Files.walk(data)) {
            return walk.filter(p -> {
                var relative = data.relativize(p);
                return p.toString().endsWith(".json") && relative.getNameCount() > 2
                        && relative.getName(1).toString().equals(kind);
            }).sorted().toList();
        }
    }

    private boolean holds(JsonObject c) {
        return switch (c.get("type").getAsString()) {
            case "neoforge:mod_loaded" -> ModList.get().isLoaded(c.get("modid").getAsString());
            case "neoforge:false" -> false;
            case "neoforge:not" -> !holds(c.getAsJsonObject("value"));
            case "neoforge:item_exists" -> BuiltInRegistries.ITEM.containsKey(ResourceLocation.parse(c.get("item").getAsString()));
            case "neoforge:tag_empty" -> !BuiltInRegistries.ITEM
                    .getTag(TagKey.create(Registries.ITEM, ResourceLocation.parse(c.get("tag").getAsString())))
                    .map(t -> t.size() > 0).orElse(false);
            default -> throw new IllegalArgumentException("unknown condition " + c);
        };
    }

    private void recipes(Map<ResourceLocation, List<ResourceLocation>> listed) throws Exception {
        var manager = server.getRecipeManager();
        int total = 0, active = 0, off = 0, waiting = 0;
        var wrong = new ArrayList<String>();
        var unlisted = new ArrayList<String>();
        var byType = new TreeMap<String, List<String>>();
        var restorable = new ArrayList<String>();
        var absent = new TreeMap<String, Integer>();
        for (String pack : List.of("data_errors", "recipe_fixes")) {
            Path data = root().resolve(pack).resolve("data");
            for (Path file : files(data, "recipe")) {
                total++;
                var id = id(data, file, 2);
                var recipe = json(file);
                boolean expected = true, disabled = false;
                for (JsonElement c : recipe.has("neoforge:conditions") ? recipe.getAsJsonArray("neoforge:conditions")
                        : new com.google.gson.JsonArray()) {
                    expected &= holds(c.getAsJsonObject());
                    disabled |= c.getAsJsonObject().get("type").getAsString().equals("neoforge:false");
                }
                var loaded = manager.byKey(id);
                if (expected != loaded.isPresent()) {
                    wrong.add(id + (expected ? " should be loaded" : " should not be loaded"));
                }
                if (loaded.isPresent()) {
                    active++;
                    var type = BuiltInRegistries.RECIPE_TYPE.getKey(loaded.get().value().getType());
                    byType.computeIfAbsent(String.valueOf(type), k -> new ArrayList<>()).add(id.toString());
                    if (!listed.containsKey(id)) {
                        unlisted.add(id + " [" + type + "]");
                    }
                } else if (disabled) {
                    off++;
                    if (ModList.get().isLoaded(id.getNamespace())) {
                        review(id, restorable);
                    } else {
                        absent.merge(id.getNamespace(), 1, Integer::sum);
                    }
                } else {
                    waiting++;
                    Probe.log("  waiting " + id + " " + recipe.get("neoforge:conditions"));
                }
            }
        }
        Probe.log("repaired recipe files " + total + ": loaded " + active + ", switched off " + off
                + ", waiting for something absent " + waiting + ", wrong " + wrong.size());
        wrong.forEach(w -> Probe.log("  WRONG " + w));
        Probe.log("loaded but not in JEI " + unlisted.size());
        unlisted.forEach(u -> Probe.log("  NOT IN JEI " + u));
        byType.forEach((type, ids) -> Probe.log("type " + type + " " + ids.size() + " e.g. " + ids.get(0)));
        Probe.log("switched off, mod not installed " + absent);
        Probe.log("switched off although everything it names exists " + restorable.size());
        restorable.forEach(r -> Probe.log("  REVIEW " + r));
    }

    /** Reads the mod's own copy of a switched off recipe and says so when every name in it exists. */
    private void review(ResourceLocation id, List<String> restorable) throws Exception {
        var file = ModList.get().getModContainerById(id.getNamespace()).orElseThrow().getModInfo().getOwningFile().getFile()
                .findResource("data", id.getNamespace(), "recipe", id.getPath() + ".json");
        if (!Files.exists(file)) {
            Probe.log("  no original in the mod for " + id);
            return;
        }
        var missing = new ArrayList<String>();
        JsonObject original;
        try {
            original = json(file);
        } catch (IllegalStateException | com.google.gson.JsonParseException notARecipe) {
            Probe.log("  the mod's original is not a recipe or not valid JSON " + id);
            return;
        }
        scan(original, "", missing);
        if (missing.isEmpty()) {
            restorable.add(id + " " + original);
        }
    }

    private void scan(JsonElement element, String key, List<String> missing) {
        if (element.isJsonObject()) {
            element.getAsJsonObject().entrySet().forEach(e -> {
                if (!e.getKey().equals("neoforge:conditions")) {
                    scan(e.getValue(), e.getKey(), missing);
                }
            });
        } else if (element.isJsonArray()) {
            element.getAsJsonArray().forEach(e -> scan(e, key, missing));
        } else if (element.getAsJsonPrimitive().isString()) {
            var name = ResourceLocation.tryParse(element.getAsString());
            if (name == null || !element.getAsString().contains(":")) {
                return;
            }
            if (key.equals("tag")) {
                boolean filled = BuiltInRegistries.ITEM.getTag(TagKey.create(Registries.ITEM, name)).map(t -> t.size() > 0).orElse(false)
                        || BuiltInRegistries.FLUID.getTag(TagKey.create(Registries.FLUID, name)).map(t -> t.size() > 0).orElse(false);
                if (!filled) {
                    missing.add("#" + name);
                }
            } else if (List.of("item", "id", "fluid", "result", "ingredient").contains(key)
                    && !BuiltInRegistries.ITEM.containsKey(name) && !BuiltInRegistries.FLUID.containsKey(name)) {
                missing.add(name.toString());
            }
        }
    }

    private void tags() throws Exception {
        int files = 0, present = 0, absent = 0;
        var wrong = new ArrayList<String>();
        var sources = new LinkedHashMap<String, Path>();
        for (String pack : PACKS) {
            sources.put(pack, root().resolve(pack).resolve("data"));
        }
        sources.put("data", ModList.get().getModFileById("atccompat").getFile().findResource("data"));
        for (var source : sources.entrySet()) {
            for (Path file : files(source.getValue(), "tags")) {
                // ns/tags/<registry...>/<name>: the registry folder is one part, or two under worldgen.
                var relative = source.getValue().relativize(file);
                boolean worldgen = relative.getName(2).toString().equals("worldgen");
                var id = id(source.getValue(), file, worldgen ? 4 : 3);
                String folder = worldgen ? "worldgen/" + relative.getName(3) : relative.getName(2).toString();
                Registry<?> registry = switch (folder) {
                    case "item" -> BuiltInRegistries.ITEM;
                    case "block" -> BuiltInRegistries.BLOCK;
                    case "fluid" -> BuiltInRegistries.FLUID;
                    case "entity_type" -> BuiltInRegistries.ENTITY_TYPE;
                    default -> server.registryAccess().registryOrThrow(ResourceKeys.of(folder));
                };
                files++;
                var values = json(file).getAsJsonArray("values");
                var members = members(registry, id);
                var missing = new ArrayList<String>();
                for (JsonElement value : values) {
                    String entry = value.isJsonObject() ? value.getAsJsonObject().get("id").getAsString() : value.getAsString();
                    var wanted = entry.startsWith("#") ? members(registry, ResourceLocation.parse(entry.substring(1)))
                            : registry.containsKey(ResourceLocation.parse(entry)) ? List.of(entry) : List.<String>of();
                    if (wanted.isEmpty()) {
                        absent++;
                        missing.add(entry);
                    }
                    for (String member : wanted) {
                        present++;
                        if (!members.contains(member)) {
                            wrong.add(folder + " #" + id + " lacks " + member + " (" + source.getKey() + ")");
                        }
                    }
                }
                if (source.getKey().equals("data_errors") || source.getKey().equals("tracks_fixes")) {
                    Probe.log("  " + source.getKey() + " " + folder + " #" + id + " = " + members + " absent " + missing);
                }
            }
        }
        Probe.log("repaired tag files " + files + ": members checked " + present + ", optional entries that do not exist "
                + absent + ", wrong " + wrong.size());
        wrong.forEach(w -> Probe.log("  WRONG " + w));
    }

    private static <T> List<String> members(Registry<T> registry, ResourceLocation tag) {
        return registry.getTag(TagKey.create(registry.key(), tag))
                .map(set -> set.stream().map(h -> h.getRegisteredName()).toList()).orElse(List.of());
    }

    private static final class ResourceKeys {
        static <T> net.minecraft.resources.ResourceKey<Registry<T>> of(String folder) {
            return net.minecraft.resources.ResourceKey.createRegistryKey(ResourceLocation.parse(folder));
        }
    }
}
