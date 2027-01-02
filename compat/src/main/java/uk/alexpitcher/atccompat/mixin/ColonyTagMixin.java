package uk.alexpitcher.atccompat.mixin;

import java.util.List;

import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Autonomous Colonies marks its colonies with keys in the colony's saved data. MineColonies builds that data anew
 * whenever the colony changed, without keys it does not know, so the marks were gone at once and the mod no longer
 * ran its own colonies. This carries them over.
 */
@Mixin(targets = "com.minecolonies.core.colony.Colony", remap = false)
public class ColonyTagMixin {
    @Shadow
    private CompoundTag colonyTag;

    @Inject(method = "write", at = @At("HEAD"))
    private void atccompat$keepMarks(CompoundTag written, HolderLookup.Provider registries,
            CallbackInfoReturnable<CompoundTag> cir) {
        if (colonyTag == null || colonyTag == written) {
            return;
        }
        for (String key : List.copyOf(colonyTag.getAllKeys())) {
            Tag mark = key.startsWith("autonomous_colonies_") ? colonyTag.get(key) : null;
            if (mark != null) {
                written.put(key, mark.copy());
            }
        }
    }
}
