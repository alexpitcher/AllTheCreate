package uk.alexpitcher.atccompat;

import java.util.List;

import net.minecraft.world.level.material.Fluid;
import net.neoforged.neoforge.fluids.FluidStack;

/**
 * Stands in for Create's FluidIngredient, which Create has removed, in the JEI page of Create Egg Production.
 * AtcMixinPlugin points the page here, so the two methods keep the names and shapes of the removed ones.
 */
public final class EggWater {
    private final FluidStack fluid;

    private EggWater(FluidStack fluid) {
        this.fluid = fluid;
    }

    public static EggWater fromFluid(Fluid fluid, int amount) {
        return new EggWater(new FluidStack(fluid, amount));
    }

    public List<FluidStack> getMatchingFluidStacks() {
        return List.of(fluid);
    }
}
