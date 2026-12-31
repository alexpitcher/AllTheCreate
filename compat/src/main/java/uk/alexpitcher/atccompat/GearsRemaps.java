package uk.alexpitcher.atccompat;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Calls Gears n' Kinetics' own remapping, which turns Design n' Decor's gear blocks and items into its own. The handles
 * are constants, so a call costs no more than the direct one and allocates nothing.
 */
public final class GearsRemaps {
    private static final MethodHandle BLOCK = find("remapBlock", Block.class);
    private static final MethodHandle STATE = find("remapBlockState", BlockState.class);
    private static final MethodHandle ITEM = find("remapItem", Item.class);
    private static final MethodHandle STACK = find("remapItemStack", ItemStack.class);

    private GearsRemaps() {
    }

    private static MethodHandle find(String name, Class<?> type) {
        try {
            Class<?> remapper = Class.forName("dev.lopyluna.gnkinetics.content.utils.GearsRemapper", true,
                    GearsRemaps.class.getClassLoader());
            return MethodHandles.publicLookup().findStatic(remapper, name, MethodType.methodType(type, type));
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("ATC compat: Gears n' Kinetics changed its remapper; review GearsRemaps", e);
        }
    }

    public static Block block(Block block) {
        try {
            return (Block) BLOCK.invokeExact(block);
        } catch (Throwable e) {
            throw rethrow(e);
        }
    }

    public static BlockState state(BlockState state) {
        try {
            return (BlockState) STATE.invokeExact(state);
        } catch (Throwable e) {
            throw rethrow(e);
        }
    }

    public static Item item(Item item) {
        try {
            return (Item) ITEM.invokeExact(item);
        } catch (Throwable e) {
            throw rethrow(e);
        }
    }

    public static ItemStack stack(ItemStack stack) {
        try {
            return (ItemStack) STACK.invokeExact(stack);
        } catch (Throwable e) {
            throw rethrow(e);
        }
    }

    private static RuntimeException rethrow(Throwable e) {
        if (e instanceof Error error) {
            throw error;
        }
        return e instanceof RuntimeException runtime ? runtime : new IllegalStateException(e);
    }
}
