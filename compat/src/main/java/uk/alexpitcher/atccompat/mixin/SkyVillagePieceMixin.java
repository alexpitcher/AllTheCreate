package uk.alexpitcher.atccompat.mixin;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.ServerLevelAccessor;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.levelgen.structure.BoundingBox;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructurePlaceSettings;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplate;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * The mod places its villages chunk by chunk, and each time the game copies all blocks of the village before it looks
 * which ones are in that chunk. The largest has 1.4 million blocks. Placing it took 11 to 17 seconds, and terrain is
 * generated one step at a time, so everything else waited. Give the game only the blocks of this chunk.
 *
 * Only for this mod: doing it for every structure in StructureTemplate made airships vanish in the full pack.
 */
@Mixin(targets = "createskyvillage.worldgen.piece.ChunkSafeTemplatePiece")
abstract class SkyVillagePieceMixin {
    @Redirect(method = "postProcess", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/levelgen/structure/templatesystem/StructureTemplate;placeInWorld(Lnet/minecraft/world/level/ServerLevelAccessor;Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/levelgen/structure/templatesystem/StructurePlaceSettings;Lnet/minecraft/util/RandomSource;I)Z"))
    private boolean atccompat$placeThisChunk(StructureTemplate village, ServerLevelAccessor level, BlockPos offset, BlockPos pos,
                                             StructurePlaceSettings settings, RandomSource random, int flags) {
        BoundingBox box = settings.getBoundingBox();
        // The mod never turns its villages. If it starts to, the positions below would be wrong.
        if (box == null || settings.getRotation() != Rotation.NONE || settings.getMirror() != Mirror.NONE) {
            return village.placeInWorld(level, offset, pos, settings, random, flags);
        }
        StructureTemplateAccessor whole = (StructureTemplateAccessor) village;
        StructureTemplate part = new StructureTemplate();
        StructureTemplateAccessor target = (StructureTemplateAccessor) part;
        target.atccompat$setSize(village.getSize());
        target.atccompat$entities().addAll(whole.atccompat$entities());
        for (StructureTemplate.Palette palette : whole.atccompat$palettes()) {
            List<StructureTemplate.StructureBlockInfo> here = new ArrayList<>();
            for (StructureTemplate.StructureBlockInfo block : palette.blocks()) {
                BlockPos at = block.pos();
                if (box.isInside(at.getX() + offset.getX(), at.getY() + offset.getY(), at.getZ() + offset.getZ())) {
                    here.add(block);
                }
            }
            target.atccompat$palettes().add(StructurePaletteAccessor.atccompat$create(here));
        }
        return part.placeInWorld(level, offset, pos, settings, random, flags);
    }
}
