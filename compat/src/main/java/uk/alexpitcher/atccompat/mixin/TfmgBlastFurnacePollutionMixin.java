package uk.alexpitcher.atccompat.mixin;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.AdpotherEmissions;

/**
 * Pollution of the Realms looks for the blast furnace using up a fuel item in {@code tick}. TFMG now keeps a fuel
 * count and lowers it while a recipe runs, so report one coke dust, its only fuel, each time the count drops.
 */
@Pseudo
@Mixin(targets = "com.drmangotea.tfmg.content.machinery.metallurgy.blast_furnace.BlastFurnaceOutputBlockEntity", remap = false)
public class TfmgBlastFurnacePollutionMixin {
    @Inject(method = "manageRecipe", at = @At(value = "FIELD", opcode = Opcodes.PUTFIELD, shift = At.Shift.AFTER,
            target = "Lcom/drmangotea/tfmg/content/machinery/metallurgy/blast_furnace/BlastFurnaceOutputBlockEntity;fuel:I"))
    private void atccompat$reportBurnedFuel(CallbackInfo ci) {
        var coke = BuiltInRegistries.ITEM.get(ResourceLocation.fromNamespaceAndPath("tfmg", "coal_coke_dust"));
        AdpotherEmissions.fuelBurned(new ItemStack(coke), 1, this);
    }
}
