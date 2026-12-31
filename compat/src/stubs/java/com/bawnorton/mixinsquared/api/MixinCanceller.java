package com.bawnorton.mixinsquared.api;

import java.util.List;

/** MixinSquared's interface, for compiling only. It is not part of atccompat.jar. */
public interface MixinCanceller {
    boolean shouldCancel(List<String> targetClassNames, String mixinClassName);
}
