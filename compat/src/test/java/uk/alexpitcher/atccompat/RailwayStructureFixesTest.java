package uk.alexpitcher.atccompat;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.util.datafix.DataFixTypes;

public final class RailwayStructureFixesTest {
    public static void main(String[] args) {
        CompoundTag template = new CompoundTag();
        ListTag palette = new ListTag();
        CompoundTag state = new CompoundTag();
        state.putString("Name", "minecraft:oak_planks");
        palette.add(state);
        template.put("palette", palette);
        require(RailwayStructureFixes.canSkip(DataFixTypes.STRUCTURE, template), "ordinary structures skip only custom DFU");
        require(!RailwayStructureFixes.canSkip(DataFixTypes.CHUNK, template), "chunks must retain all migrations");
        for (String name : new String[]{"railways:mono_bogey_upside_down", "railways:track_biomesoplenty_cherry",
                "railways:smokestack_streamlined", "railways:brass_locometal_smokebox", "railways:other"}) {
            state.putString("Name", name);
            require(!RailwayStructureFixes.canSkip(DataFixTypes.STRUCTURE, template), "railway state must migrate: " + name);
        }
        state.putString("Name", "minecraft:oak_planks");
        CompoundTag nbt = new CompoundTag();
        ListTag nested = new ListTag();
        nested.add(StringTag.valueOf("railways:track_byg_cherry"));
        nbt.put("nested", nested);
        template.put("entities", nbt);
        require(!RailwayStructureFixes.canSkip(DataFixTypes.STRUCTURE, template), "nested identifiers retain migration");
        template.remove("entities");
        template.putString("railways:custom", "unrelated");
        require(!RailwayStructureFixes.canSkip(DataFixTypes.STRUCTURE, template), "unusual keys fail open");
        template.remove("railways:custom");
        CompoundTag deep = template;
        for (int i = 0; i < 64; i++) {
            CompoundTag child = new CompoundTag();
            deep.put("deep", child);
            deep = child;
        }
        require(!RailwayStructureFixes.canSkip(DataFixTypes.STRUCTURE, template), "pathological NBT fails open");
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
