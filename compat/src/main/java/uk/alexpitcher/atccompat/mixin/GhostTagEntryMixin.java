package uk.alexpitcher.atccompat.mixin;

import java.util.List;
import java.util.Map;
import java.util.Set;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.tags.TagLoader;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Create: Broken Bad puts two bells it never registers into create:wrench_pickup. One unknown entry empties the whole
 * tag, and a datapack's "remove" does not help: the entry is still reported missing. So they are dropped as read.
 */
@Mixin(TagLoader.class)
public class GhostTagEntryMixin {
    private static final Set<String> GHOSTS = Set.of("createbb:brass_call_bell", "createbb:trapped_brass_call_bell");

    @Inject(method = "load", at = @At("RETURN"))
    private void atccompat$dropGhosts(ResourceManager resources,
            CallbackInfoReturnable<Map<ResourceLocation, List<TagLoader.EntryWithSource>>> result) {
        result.getReturnValue().values()
                .forEach(entries -> entries.removeIf(e -> GHOSTS.contains(e.entry().toString())));
    }
}
