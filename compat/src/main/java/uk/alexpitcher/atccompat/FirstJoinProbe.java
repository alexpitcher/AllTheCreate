package uk.alexpitcher.atccompat;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/** Read-only, console-only CI diagnostic. Not registered without the explicit test JVM flag. */
public final class FirstJoinProbe {
    private FirstJoinProbe() {}

    public static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atccompat-first-join")
                .requires(source -> source.hasPermission(4) && source.getEntity() == null)
                .executes(context -> {
                    var source = context.getSource();
                    var players = source.getServer().getPlayerList().getPlayers();
                    if (players.size() != 1) {
                        source.sendFailure(Component.literal("Expected exactly one disposable test player"));
                        return 0;
                    }
                    ServerPlayer player = players.getFirst();
                    var recipes = source.getServer().getRecipeManager().getRecipes();
                    List<String> available = recipes.stream().map(r -> r.id().toString()).sorted().toList();
                    List<String> known = recipes.stream().filter(r -> player.getRecipeBook().contains(r.id()))
                            .map(r -> r.id().toString()).sorted().toList();
                    String result = "ATC_FIRST_JOIN_RECIPES available=" + available.size() + ":" + digest(available)
                            + " known=" + known.size() + ":" + digest(known);
                    source.sendSuccess(() -> Component.literal(result), false);
                    return 1;
                }));
    }

    private static String digest(List<String> names) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(String.join("\n", names).getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
