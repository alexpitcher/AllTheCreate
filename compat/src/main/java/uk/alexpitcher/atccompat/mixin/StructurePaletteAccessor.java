package uk.alexpitcher.atccompat.mixin;

import java.util.List;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplate;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Invoker;

@Mixin(StructureTemplate.Palette.class)
public interface StructurePaletteAccessor {
    @Invoker("<init>")
    static StructureTemplate.Palette atccompat$create(List<StructureTemplate.StructureBlockInfo> blocks) {
        throw new AssertionError("Replaced by Mixin");
    }
}
