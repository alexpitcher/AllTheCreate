package uk.alexpitcher.atccompat;

import java.util.List;
import java.util.Set;

import com.bawnorton.mixinsquared.api.MixinCanceller;

/**
 * Switches off mixins in other mods that allocate on hot paths; atccompat has its own, which do not.
 * <p>
 * Gears n' Kinetics remaps Design n' Decor's gears with cancellable injectors on getBlock, defaultBlockState,
 * getItem and setBlock. Each one allocates a callback object on every call, which was 29 to 37% of everything
 * allocated in a single-player recording (issue 111). The GearsRemap* mixins do the same work without allocating.
 * <p>
 * Iris allows capital letters in resource paths the same way, on every character checked: 9.5% of the allocation while
 * flying into new terrain. IrisPathMixin replaces it.
 */
public class AtcMixinCanceller implements MixinCanceller {
    private static final String PACKAGE = "dev.lopyluna.gnkinetics.mixins.remappings.";
    private static final Set<String> REPLACED = Set.of("BlockMixin", "BlockStateBaseMixin", "ItemMixin",
            "ItemStackMixin", "LevelChunkSectionMixin", "LevelMixin");

    @Override
    public boolean shouldCancel(List<String> targetClassNames, String mixinClassName) {
        if (mixinClassName.equals("net.irisshaders.iris.mixin.texture.MixinResourceLocation")) {
            return true;
        }
        return mixinClassName.startsWith(PACKAGE) && REPLACED.contains(mixinClassName.substring(PACKAGE.length()));
    }
}
