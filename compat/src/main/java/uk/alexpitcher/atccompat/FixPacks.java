package uk.alexpitcher.atccompat;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.PackType;
import net.minecraft.server.packs.repository.Pack;
import net.minecraft.server.packs.repository.PackSource;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.event.AddPackFindersEvent;

/**
 * Offers every folder in our JAR's datapacks/ as an always-on datapack above the mods' own data. Shipped this way,
 * instead of in a world folder, the fixes also reach single-player worlds.
 */
final class FixPacks {
    private FixPacks() {
    }

    static void add(AddPackFindersEvent event) {
        if (event.getPackType() != PackType.SERVER_DATA) {
            addAssetFixes(event);
            return;
        }
        for (String name : folders("datapacks")) {
            event.addPackFinders(ResourceLocation.fromNamespaceAndPath("atccompat", "datapacks/" + name), PackType.SERVER_DATA,
                    Component.literal("AllTheCreate " + name), PackSource.BUILT_IN, true, Pack.Position.TOP);
        }
    }

    /** Each folder in resourcepacks/ repairs the assets of the mod it is named after, and loads only with it. */
    private static void addAssetFixes(AddPackFindersEvent event) {
        for (String mod : folders("resourcepacks")) {
            if (ModList.get().isLoaded(mod)) {
                event.addPackFinders(ResourceLocation.fromNamespaceAndPath("atccompat", "resourcepacks/" + mod), PackType.CLIENT_RESOURCES,
                        Component.literal("AllTheCreate " + mod), PackSource.BUILT_IN, true, Pack.Position.TOP);
            }
        }
    }

    private static List<String> folders(String parent) {
        Path root = ModList.get().getModFileById("atccompat").getFile().findResource(parent);
        try (Stream<Path> folders = Files.list(root)) {
            return folders.map(p -> p.getFileName().toString().replace("/", "")).sorted().toList();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
