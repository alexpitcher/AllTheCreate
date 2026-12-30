# AllTheCreate agent instructions

- Treat Minecraft 1.21.1 / NeoForge as the current test target. Do not silently switch loaders or remove candidates.
- Read README.md; pin exact project/version or CurseForge project/file IDs and retain a reviewable lock.
- Run unit tests and profile-specific smoke tests. Report exact checks, untested functionality and failure logs.
- Never mark a mod verified just because it boots; keep candidates separate from proven release profiles.
- Do not commit JARs, worlds, API keys, EULA files or server logs. Use authorized upstream downloads and respect distribution restrictions.
- Test in disposable environments with no infrastructure access or secrets. Never use the live Train or Create world as a test target.
- Colony Caretaker stays unconfigured by default; keep active colonies empty, playerAccess NONE, extraPlayers empty, and stockHookFile empty.
- Use PRs for subsequent changes and keep human-run commands documented; no agent-specific dependency for operation.
