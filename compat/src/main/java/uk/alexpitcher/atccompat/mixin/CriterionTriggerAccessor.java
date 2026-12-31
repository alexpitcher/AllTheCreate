package uk.alexpitcher.atccompat.mixin;

import java.util.Map;
import java.util.Set;
import net.minecraft.advancements.CriterionTrigger;
import net.minecraft.advancements.critereon.SimpleCriterionTrigger;
import net.minecraft.server.PlayerAdvancements;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** Lets {@link ServerRecipeBookMixin} read who is waiting for a trigger. */
@Mixin(SimpleCriterionTrigger.class)
public interface CriterionTriggerAccessor {
    @Accessor("players")
    Map<PlayerAdvancements, Set<CriterionTrigger.Listener<?>>> atccompat$players();
}
