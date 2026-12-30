# atccompat

Our mod for general fixes to the AllTheCreate pack. Use it when a problem needs code. Use [overrides](../overrides/README.md) when a config or datapack is enough.

## Fixes

| Mixin | Problem | Added for |
|---|---|---|
| `BrainMixin` | Reading its own memory from a Settlements villager, which never registered it, crashed the server | Better Than Village 0.1.1 with Settlements 1.0.0-beta.nightly-121326 |
| `FrequencyNetworkHandlerMixin` | Client-only fields were stripped on dedicated servers, so the mod failed to load | Create Frequency 0.7.2 |
| `WorldGenRegionMixin` | Optional chunk lookups outside the generating region threw and built a crash report, stalling the server | Rota Roads 2.6.0 |

## Adding a fix

1. Record the evidence: the CI run, stack trace and affected mod versions.
2. Add one mixin or event handler per problem under `src/main/java/uk/alexpitcher/atccompat/`, with a comment saying what breaks without it.
3. List a new mixin in `src/main/resources/atccompat.mixins.json`. `defaultRequire` is 1, so a target that no longer exists stops the game instead of being skipped.
4. Fix behaviour in our code. Do not copy or modify another mod's JAR.
5. Add a row above, and an in-game check in [tests/ingame](../tests/ingame) if a command can show the fix.
6. Delete the fix once the mod or Minecraft no longer needs it.

## Build

Gradle 8.10.2 and Java 21, from the repository root:

```sh
gradle -p compat build
```

The NeoForge version comes from `manifest.json`. CI builds the JAR and installs it in every test game. Real servers and players need it too.
