package checks;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import atcprobe.Probe;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.phys.AABB;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.items.ItemHandlerHelper;

/** Issue 135: repaired recipes run in real, powered machines in the test world, one machine per kind. */
public class Step implements Consumer<Minecraft> {
    private record Rig(String recipe, String kind, BlockPos at, List<BlockPos> outputs) {
    }

    private final List<Rig> rigs = new ArrayList<>();
    private MinecraftServer server;
    private ServerLevel level;
    private BlockPos origin;

    @Override
    public void accept(Minecraft mc) {
        server = mc.getSingleplayerServer();
        level = server.overworld();
        origin = new BlockPos(mc.player.blockPosition().getX(), 100, mc.player.blockPosition().getZ() + 8);
        Probe.sequence(40, List.of(
                () -> on(this::build),
                () -> on(this::load),
                () -> on(() -> report("after 2 s")),
                () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { },
                () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { }, () -> { },
                () -> on(() -> report("after 48 s")),
                () -> command("tp @a " + (origin.getX() + 14) + " " + (origin.getY() + 7) + " " + (origin.getZ() - 12) + " 0 25"),
                () -> { }, () -> { },
                () -> Probe.shot("135-machines")));
    }

    private void on(Runnable action) {
        server.submit(action).join();
    }

    private void command(String command) {
        on(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(), command));
    }

    private void set(BlockPos p, String state) {
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(),
                "setblock " + p.getX() + " " + p.getY() + " " + p.getZ() + " " + state);
    }

    private void build() {
        command0("fill " + coords(origin.offset(-3, -1, -3)) + " " + coords(origin.offset(34, -1, 3)) + " minecraft:stone");
        command0("fill " + coords(origin.offset(-3, 0, -3)) + " " + coords(origin.offset(34, 4, 3)) + " minecraft:air");
        fan("create_compressed:splashing/crushed_raw_copper_pile", "splashing", origin, "minecraft:water");
        fan("garnished:dye_blowing/quark/blue/framed_glass", "dye blowing", origin.offset(6, 0, 0), "create_dragons_plus:blue_dye");
        basin("create_mf:cobbled_deepslate_compact_recipe", "compacting", origin.offset(12, 0, 0), "create:mechanical_press[facing=east]");
        basin("createcafe:mixing/blood_tea_mixing", "mixing", origin.offset(18, 0, 0), "create:mechanical_mixer");
        top("vintage:rolling/aluminum_ingot", "rolling", origin.offset(24, 0, 0), "createaddition:rolling_mill[facing=north]");
        top("cbc_at:cutting/rocket_pod_breech_cast_mould", "cutting", origin.offset(30, 0, 0), "create:mechanical_saw[facing=up]");
    }

    private void command0(String command) {
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(), command);
    }

    private static String coords(BlockPos p) {
        return p.getX() + " " + p.getY() + " " + p.getZ();
    }

    /** Motor, fan, a contained fluid source in the airflow, then a depot. */
    private void fan(String recipe, String kind, BlockPos at, String fluid) {
        set(at, "create:creative_motor[facing=east]{ScrollValue:128}");
        set(at.east(2).north(), "minecraft:glass");
        set(at.east(2).south(), "minecraft:glass");
        set(at.east(3), "create:depot");
        set(at.east(2), fluid);
        set(at.east(), "create:encased_fan[facing=east]");
        rigs.add(new Rig(recipe, kind, at.east(3), List.of(at.east(3))));
    }

    private void basin(String recipe, String kind, BlockPos at, String machine) {
        set(at, "create:basin");
        set(at.above(2), machine);
        if (machine.contains("mixer")) {
            set(at.above(2).west(), "create:cogwheel[axis=y]");
            set(at.above(1).west(), "create:creative_motor[facing=up]{ScrollValue:128}");
        } else {
            set(at.above(2).west(), "create:creative_motor[facing=east]{ScrollValue:64}");
        }
        rigs.add(new Rig(recipe, kind, at, List.of(at)));
    }

    /** A machine that takes items dropped on top, with a motor on whichever side turns it. */
    private void top(String recipe, String kind, BlockPos at, String machine) {
        set(at, machine);
        if (machine.contains("saw")) {
            command0("data merge block " + coords(at) + " {Filter:{id:\"cbc_at:rocket_pod_breech_mould\",count:1},FilterAmount:64,UpTo:1b}");
        }
        for (var side : net.minecraft.core.Direction.Plane.HORIZONTAL) {
            set(at.relative(side), "create:creative_motor[facing=" + side.getOpposite().getName() + "]{ScrollValue:64}");
            if (side == turning(machine)) {
                break;
            }
            set(at.relative(side), "minecraft:air");
        }
        rigs.add(new Rig(recipe, kind, at, List.of(at)));
    }

    /** The side its shaft is on: a rolling mill facing north turns on x, a saw facing up on x as well. */
    private static net.minecraft.core.Direction turning(String machine) {
        return machine.contains("rolling") ? net.minecraft.core.Direction.SOUTH : net.minecraft.core.Direction.WEST;
    }

    private float speed(BlockPos p) {
        var entity = level.getBlockEntity(p);
        return entity == null ? 0 : entity.saveWithoutMetadata(level.registryAccess()).getFloat("Speed");
    }

    private Recipe<?> recipe(String id) {
        return server.getRecipeManager().byKey(ResourceLocation.parse(id)).orElseThrow().value();
    }

    private void load() {
        for (Rig rig : rigs) {
            var recipe = recipe(rig.recipe);
            var items = new ArrayList<ItemStack>();
            recipe.getIngredients().forEach(i -> {
                if (!i.isEmpty()) {
                    items.add(i.getItems()[0].copyWithCount(1));
                }
            });
            var fluids = new ArrayList<FluidStack>();
            if (recipe instanceof com.simibubi.create.content.processing.recipe.ProcessingRecipe<?, ?> processing) {
                processing.getFluidIngredients().forEach(f -> fluids.add(f.getFluids()[0].copyWithAmount(f.amount())));
                if (!processing.getRequiredHeat().name().equals("NONE")) {
                    set(rig.at.below(), "create:blaze_burner[blaze=" + (processing.getRequiredHeat().name().equals("HEATED")
                            ? "kindled" : "seething") + "]{fuelLevel:" + (processing.getRequiredHeat().name().equals("HEATED") ? 1 : 2)
                            + ",burnTimeRemaining:20000}");
                }
            }
            var result = recipe.getResultItem(level.registryAccess());
            if (rig.kind.equals("compacting") && !result.isEmpty()) {
                command0("data merge block " + coords(rig.at) + " {Filter:{id:\"" + BuiltInRegistries.ITEM.getKey(result.getItem())
                        + "\",count:1},FilterAmount:64,UpTo:1b}");
            }
            if (rig.kind.equals("rolling") || rig.kind.equals("cutting")) {
                for (ItemStack stack : items) {
                    var entity = new ItemEntity(level, rig.at.getX() + 0.5, rig.at.getY() + 1.2, rig.at.getZ() + 0.5, stack, 0, 0, 0);
                    level.addFreshEntity(entity);
                }
            } else {
                var handler = level.getCapability(Capabilities.ItemHandler.BLOCK, rig.at, null);
                for (ItemStack stack : items) {
                    var left = ItemHandlerHelper.insertItemStacked(handler, stack, false);
                    if (!left.isEmpty()) {
                        Probe.log("  could not insert " + left + " for " + rig.kind);
                    }
                }
                var tank = level.getCapability(Capabilities.FluidHandler.BLOCK, rig.at, null);
                for (FluidStack fluid : fluids) {
                    int took = tank.fill(fluid, IFluidHandler.FluidAction.EXECUTE);
                    if (took < fluid.getAmount()) {
                        Probe.log("  tank took " + took + " of " + fluid.getAmount() + " for " + rig.kind);
                    }
                }
            }
            Probe.log(rig.kind + " " + rig.recipe + " in " + items + " " + fluids.stream()
                    .map(f -> f.getAmount() + "mB " + BuiltInRegistries.FLUID.getKey(f.getFluid())).toList());
        }
    }

    private void report(String when) {
        Probe.log(when);
        for (Rig rig : rigs) {
            var found = new ArrayList<String>();
            var handler = level.getCapability(Capabilities.ItemHandler.BLOCK, rig.at, null);
            if (handler != null) {
                for (int i = 0; i < handler.getSlots(); i++) {
                    if (!handler.getStackInSlot(i).isEmpty()) {
                        found.add(handler.getStackInSlot(i).toString());
                    }
                }
            }
            var tank = level.getCapability(Capabilities.FluidHandler.BLOCK, rig.at, null);
            if (tank != null) {
                for (int i = 0; i < tank.getTanks(); i++) {
                    var f = tank.getFluidInTank(i);
                    if (!f.isEmpty()) {
                        found.add(f.getAmount() + "mB " + BuiltInRegistries.FLUID.getKey(f.getFluid()));
                    }
                }
            }
            level.getEntitiesOfClass(ItemEntity.class, new AABB(rig.at).inflate(rig.kind.equals("rolling") || rig.kind.equals("cutting") ? 2.9 : 2.4)).forEach(e -> found.add("dropped " + e.getItem()));
            var result = recipe(rig.recipe).getResultItem(level.registryAccess());
            if (rig.kind.equals("rolling")) {
                result = new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse("vintage:aluminum_rod")));
            }
            var expected = result;
            boolean done = !result.isEmpty() && found.stream()
                    .anyMatch(s -> s.endsWith(" " + BuiltInRegistries.ITEM.getKey(expected.getItem())));
            if (recipe(rig.recipe) instanceof com.simibubi.create.content.processing.recipe.ProcessingRecipe<?, ?> p
                    && result.isEmpty() && !p.getFluidResults().isEmpty()) {
                var fluid = BuiltInRegistries.FLUID.getKey(p.getFluidResults().get(0).getFluid()).toString();
                done = found.stream().anyMatch(s -> s.endsWith(" " + fluid));
            }
            float speed = speed(rig.kind.contains("blowing") || rig.kind.equals("splashing") ? rig.at.west(2)
                    : rig.kind.equals("compacting") || rig.kind.equals("mixing") ? rig.at.above(2) : rig.at);
            Probe.log("  " + rig.kind + " " + (done ? "PRODUCED" : "not yet") + " " + result + " speed " + speed + " holds " + found);
        }
    }
}
