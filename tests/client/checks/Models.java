package checks;

import java.util.ArrayList;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.block.model.BakedQuad;
import net.minecraft.client.renderer.texture.MissingTextureAtlasSprite;
import net.minecraft.client.resources.model.BakedModel;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.util.RandomSource;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;

/** Lists every item and default block state that draws with the missing model or texture, to compare settings. */
public class Step implements Consumer<Minecraft> {
    private static boolean missing(Minecraft mc, BakedModel model, BlockState state) {
        if (model == mc.getModelManager().getMissingModel()) {
            return true;
        }
        var random = RandomSource.create(42);
        var quads = new ArrayList<BakedQuad>(model.getQuads(state, null, random));
        for (var side : Direction.values()) {
            quads.addAll(model.getQuads(state, side, random));
        }
        return quads.stream().anyMatch(q -> q.getSprite().contents().name().equals(MissingTextureAtlasSprite.getLocation()));
    }

    @Override
    public void accept(Minecraft mc) {
        int items = 0, blocks = 0, badItems = 0, badBlocks = 0, errors = 0;
        for (var item : BuiltInRegistries.ITEM) {
            var id = BuiltInRegistries.ITEM.getKey(item);
            items++;
            try {
                if (missing(mc, mc.getItemRenderer().getModel(new ItemStack(item), mc.level, null, 0), null)) {
                    badItems++;
                    Probe.log("ITEM " + id);
                }
            } catch (Exception failure) {
                errors++;
                Probe.log("ERROR item " + id + " " + failure.getClass().getSimpleName());
            }
        }
        for (var block : BuiltInRegistries.BLOCK) {
            var state = block.defaultBlockState();
            if (state.getRenderShape() != net.minecraft.world.level.block.RenderShape.MODEL) {
                continue;
            }
            var id = BuiltInRegistries.BLOCK.getKey(block);
            blocks++;
            try {
                if (missing(mc, mc.getBlockRenderer().getBlockModel(state), state)) {
                    badBlocks++;
                    Probe.log("BLOCK " + id);
                }
            } catch (Exception failure) {
                errors++;
                Probe.log("ERROR block " + id + " " + failure.getClass().getSimpleName());
            }
        }
        Probe.log("items " + badItems + "/" + items + " blocks " + badBlocks + "/" + blocks + " errors " + errors);
    }
}
