# Integration files

Our changes to the combined pack. Nothing here edits a mod JAR.

| Folder | Copied to | Tested by |
|---|---|---|
| `config/` | `config/` | server and client |
| `defaultconfigs/` | `defaultconfigs/` | server and client |

Our datapacks are in [compat/src/main/resources/datapacks](../compat/src/main/resources/datapacks). `atccompat` loads them above the mods' data in every world, single-player included. A new one needs its own folder there with a `pack.mcmeta`.

For each integration:

1. Add the smallest override here.
2. Add a command and its expected reply to [tests/ingame/combined.json](../tests/ingame/combined.json).
   `initial` checks run on the new world, `restart` checks after a save and restart.
3. If it fixes a load error, delete that line from [tests/baseline](../tests/baseline).
   Never add lines just to turn a run green.
   [DATA_ERRORS.md](../research/DATA_ERRORS.md) says what the remaining lines mean.

The client pack includes `config/` and `defaultconfigs/`. So do the server files of a release.
