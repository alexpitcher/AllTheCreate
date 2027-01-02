package com.simibubi.create.foundation.blockEntity;

import net.minecraft.core.BlockPos;

/** The one method of Create's interface that atccompat calls, to compile against. Not shipped. */
public interface IMultiBlockEntityContainer {
    BlockPos getController();
}
