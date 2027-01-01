package uk.alexpitcher.atccompat;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.Tag;
import net.minecraft.util.datafix.DataFixTypes;

/**
 * Steam 'n' Rails 0.3.0-beta.2 registers four block-state migration rules,
 * all matching the railways namespace. Vanilla's DFU has already run.
 * Preserve the upstream pass whenever any railway identifier could be present.
 */
public final class RailwayStructureFixes {
    private RailwayStructureFixes() {}

    public static boolean canSkip(DataFixTypes type, CompoundTag structure) {
        return type == DataFixTypes.STRUCTURE && !mayContainRailway(structure, 0);
    }

    private static boolean mayContainRailway(Tag tag, int depth) {
        if (tag == null || depth >= 64) return true; // unknown / pathological tree: fail open
        if (tag instanceof StringTag string) {
            return string.getAsString().contains("railways:");
        }
        if (tag instanceof CompoundTag compound) {
            for (String key : compound.getAllKeys()) {
                if (key.contains("railways:") || mayContainRailway(compound.get(key), depth + 1)) return true;
            }
        } else if (tag instanceof ListTag list) {
            for (Tag element : list) {
                if (mayContainRailway(element, depth + 1)) return true;
            }
        }
        // Numeric values and primitive arrays cannot contain block-state identifiers.
        return false;
    }
}
