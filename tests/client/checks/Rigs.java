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
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.AABB;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.items.ItemHandlerHelper;

/** Issue 135: the repaired recipes of the remaining mods, each through the thing a player would use. */
public class Step implements Consumer<Minecraft> {
    private MinecraftServer server;
    private ServerLevel level;
    private BlockPos roll, wash, craft, compost, depot;

    @Override
    public void accept(Minecraft mc) {
        server = mc.getSingleplayerServer();
        level = server.overworld();
        var origin = new BlockPos(mc.player.blockPosition().getX(), 120, mc.player.blockPosition().getZ() - 10);
        roll = origin;
        wash = origin.offset(6, 0, 0);
        craft = origin.offset(14, 0, 0);
        compost = origin.offset(20, 0, 0);
        depot = origin.offset(26, 0, 0);
        List<Runnable> steps = new ArrayList<>();
        steps.add(() -> on(this::hand));
        steps.add(() -> on(this::build));
        steps.add(() -> { });
        steps.add(() -> on(this::load));
        // sequenced assembly: three deployer steps and a pressing step
        for (String tool : new String[] {"create:fluid_tank", "create:crafter_slot_cover", "create:andesite_alloy"}) {
            steps.add(() -> on(() -> deploy(tool)));
            for (int i = 0; i < 5; i++) steps.add(() -> { });
            steps.add(() -> on(() -> Probe.log("135 sequenced after " + tool + ": depot holds " + holds(depot))));
        }
        steps.add(() -> on(() -> {
            set(depot.above(2), "minecraft:air");
            set(depot.above(2).east(), "minecraft:air");
            set(depot.above(2), "create:mechanical_press[facing=east]");
            set(depot.above(2).west(), "create:creative_motor[facing=east]{ScrollValue:64}");
        }));
        for (int i = 0; i < 10; i++) steps.add(() -> { });
        steps.add(() -> on(this::report));
        Probe.sequence(20, steps);
    }

    private void on(Runnable action) {
        server.submit(() -> {
            try {
                action.run();
            } catch (Exception failure) {
                Probe.log("135 " + failure);
            }
        }).join();
    }

    private void set(BlockPos p, String state) {
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(),
                "setblock " + p.getX() + " " + p.getY() + " " + p.getZ() + " " + state);
    }

    private static ItemStack stack(String id) {
        return new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse(id)));
    }

    private ItemStack ingredient(String recipe) {
        return server.getRecipeManager().byKey(ResourceLocation.parse(recipe)).orElseThrow().value().getIngredients().get(0).getItems()[0].copyWithCount(1);
    }

    private void hand() {
        var player = server.getPlayerList().getPlayers().get(0);
        var menu = new net.minecraft.world.inventory.StonecutterMenu(98, player.getInventory(),
                net.minecraft.world.inventory.ContainerLevelAccess.create(player.level(), player.blockPosition()));
        for (String id : new String[] {"createchromaticreturn:brass_to_rotational", "createchromaticreturn:andesite_to_vertical_gearbox"}) {
            if (server.getRecipeManager().byKey(ResourceLocation.parse(id)).isEmpty()) {
                continue;
            }
            menu.getSlot(0).set(ingredient(id));
            menu.slotsChanged(menu.getSlot(0).container);
            var offered = menu.getRecipes();
            for (int i = 0; i < offered.size(); i++) {
                if (offered.get(i).id().toString().equals(id)) {
                    menu.clickMenuButton(player, i);
                    Probe.log("135 stonecutter " + id + " gave " + menu.getSlot(1).getItem());
                }
            }
            menu.getSlot(0).set(ItemStack.EMPTY);
        }
        var polish = "create_compressed:sandpaper_polishing/polished_rose_quartz_block";
        var mode = player.gameMode.getGameModeForPlayer();
        player.setItemInHand(InteractionHand.MAIN_HAND, stack("create:sand_paper"));
        player.setItemInHand(InteractionHand.OFF_HAND, ingredient(polish));
        player.getMainHandItem().use(player.level(), player, InteractionHand.MAIN_HAND);
        player.getMainHandItem().finishUsingItem(player.level(), player);
        var wanted = server.getRecipeManager().byKey(ResourceLocation.parse(polish)).orElseThrow().value()
                .getResultItem(level.registryAccess()).getItem();
        Probe.log("135 sandpaper " + mode + ": inventory now has " + player.getInventory().countItem(wanted) + " " + wanted);
        player.setItemInHand(InteractionHand.MAIN_HAND, ItemStack.EMPTY);
        player.setItemInHand(InteractionHand.OFF_HAND, ItemStack.EMPTY);
    }

    private void build() {
        for (int x = -3; x <= 30; x++) {
            for (int z = -3; z <= 3; z++) {
                level.setBlockAndUpdate(roll.offset(x, -2, z), net.minecraft.world.level.block.Blocks.STONE.defaultBlockState());
                for (int y = -1; y <= 3; y++) level.setBlockAndUpdate(roll.offset(x, y, z), net.minecraft.world.level.block.Blocks.AIR.defaultBlockState());
            }
        }
        set(roll, "createaddition:rolling_mill[facing=north]");
        set(roll.south(), "create:creative_motor[facing=north]{ScrollValue:64}");
        set(wash, "create:creative_motor[facing=east]{ScrollValue:128}");
        set(wash.east(2).north(), "minecraft:glass");
        set(wash.east(2).south(), "minecraft:glass");
        set(wash.east(3), "create:depot");
        set(wash.east(2), "minecraft:water");
        set(wash.east(), "create:encased_fan[facing=east]");
        set(craft, "create:mechanical_crafter[facing=north,pointing=down]");
        set(craft.above(), "create:mechanical_crafter[facing=north,pointing=down]");
        set(craft.south(), "create:creative_motor[facing=north]{ScrollValue:64}");
        set(compost, "mechanical_botany:mechanical_composter");
        set(compost.below(), "create:creative_motor[facing=up]{ScrollValue:64}");
        set(depot, "create:depot");
        set(depot.above(2), "create:deployer[facing=down,axis_along_first=true]");
        set(depot.above(2).east(), "create:creative_motor[facing=west]{ScrollValue:64}");
    }

    private void load() {
        var zinc = ingredient("vintage:rolling/zinc_plate");
        level.addFreshEntity(new ItemEntity(level, roll.getX() + 0.5, roll.getY() + 1.2, roll.getZ() + 0.5, zinc, 0, 0, 0));
        put(wash.east(3), ingredient("create_extra_casing:washing/green_copper_casing"));
        var match = server.getRecipeManager().byKey(ResourceLocation.parse("createbb:match")).orElseThrow().value().getIngredients();
        put(craft.above(), match.get(0).getItems()[0].copyWithCount(1));
        put(craft, match.get(1).getItems()[0].copyWithCount(1));
        set(craft.west(), "minecraft:redstone_block");
        put(compost, ingredient("mechanical_botany:composting/integration/biomesoplenty/30_per_cent").copyWithCount(64));
        put(depot, stack("createsprings:broken_portative_steam_engine"));
        Probe.log("135 loaded: zinc " + zinc + ", composter holds " + holds(compost));
    }

    private void put(BlockPos at, ItemStack item) {
        var handler = level.getCapability(Capabilities.ItemHandler.BLOCK, at, null);
        if (handler == null) {
            Probe.log("135 no inventory at " + level.getBlockState(at));
            return;
        }
        var left = ItemHandlerHelper.insertItemStacked(handler, item, false);
        if (!left.isEmpty()) Probe.log("135 could not insert " + left + " into " + level.getBlockState(at).getBlock());
    }

    private void deploy(String tool) {
        put(depot.above(2), stack(tool));
    }

    private List<String> holds(BlockPos at) {
        var found = new ArrayList<String>();
        var handler = level.getCapability(Capabilities.ItemHandler.BLOCK, at, null);
        if (handler != null) {
            for (int i = 0; i < handler.getSlots(); i++) {
                if (!handler.getStackInSlot(i).isEmpty()) found.add(handler.getStackInSlot(i).toString());
            }
        }
        var tank = level.getCapability(Capabilities.FluidHandler.BLOCK, at, null);
        if (tank != null) {
            for (int i = 0; i < tank.getTanks(); i++) {
                var f = tank.getFluidInTank(i);
                if (!f.isEmpty()) found.add(f.getAmount() + "mB " + BuiltInRegistries.FLUID.getKey(f.getFluid()));
            }
        }
        return found;
    }

    private void report() {
        for (var rig : new Object[][] {{"rolling", roll}, {"washing", wash.east(3)}, {"mechanical crafting", craft},
                {"composting", compost}, {"sequenced", depot}}) {
            var at = (BlockPos) rig[1];
            var found = holds(at);
            level.getEntitiesOfClass(ItemEntity.class, new AABB(at).inflate(2.5)).forEach(e -> found.add("dropped " + e.getItem()));
            var below = at == depot ? at.above(2) : at;
            var entity = level.getBlockEntity(below);
            Probe.log("135 " + rig[0] + ": " + found + " speed "
                    + (entity == null ? 0 : entity.saveWithoutMetadata(level.registryAccess()).getFloat("Speed")));
        }
    }
}
