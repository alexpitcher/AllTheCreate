package uk.alexpitcher.atccompat.mixin;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.advancements.CriteriaTriggers;
import net.minecraft.advancements.CriterionTrigger;
import net.minecraft.advancements.critereon.EntityPredicate;
import net.minecraft.advancements.critereon.RecipeUnlockedTrigger;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.stats.ServerRecipeBook;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.level.storage.loot.LootContext;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Quark unlocks every recipe the first time a player joins. For each one Minecraft goes through every recipe
 * advancement the player has not finished, so 34,000 recipes and thousands of advancements froze the server for
 * about 8 seconds. When many recipes are unlocked at once, go through the advancements once for all of them.
 */
@Mixin(ServerRecipeBook.class)
public class ServerRecipeBookMixin {
    @Unique
    private static final int ATCCOMPAT$MANY = 1000;
    @Unique
    private Set<ResourceLocation> atccompat$unlocked = new HashSet<>();

    @Redirect(
            method = "addRecipes",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/advancements/critereon/RecipeUnlockedTrigger;trigger(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/world/item/crafting/RecipeHolder;)V"))
    private void atccompat$collect(RecipeUnlockedTrigger trigger, ServerPlayer player, RecipeHolder<?> recipe,
                                   Collection<RecipeHolder<?>> recipes, ServerPlayer samePlayer) {
        if (recipes.size() < ATCCOMPAT$MANY) {
            trigger.trigger(player, recipe);
        } else {
            atccompat$unlocked.add(recipe.id());
        }
    }

    @Inject(method = "addRecipes", at = @At("RETURN"))
    private void atccompat$triggerOnce(Collection<RecipeHolder<?>> recipes, ServerPlayer player, CallbackInfoReturnable<Integer> cir) {
        if (atccompat$unlocked.isEmpty()) {
            return;
        }
        // Finishing an advancement can unlock more recipes and come back here, so hand over the set first.
        Set<ResourceLocation> unlocked = atccompat$unlocked;
        atccompat$unlocked = new HashSet<>();
        Set<CriterionTrigger.Listener<?>> waiting = ((CriterionTriggerAccessor) CriteriaTriggers.RECIPE_UNLOCKED)
                .atccompat$players().get(player.getAdvancements());
        if (waiting == null) {
            return;
        }
        LootContext context = EntityPredicate.createContext(player, player);
        List<CriterionTrigger.Listener<?>> met = new ArrayList<>();
        for (CriterionTrigger.Listener<?> listener : waiting) {
            if (listener.trigger() instanceof RecipeUnlockedTrigger.TriggerInstance wanted
                    && unlocked.contains(wanted.recipe())
                    && (wanted.player().isEmpty() || wanted.player().get().matches(context))) {
                met.add(listener);
            }
        }
        // Running a listener removes it from the set above.
        met.forEach(listener -> listener.run(player.getAdvancements()));
    }
}
