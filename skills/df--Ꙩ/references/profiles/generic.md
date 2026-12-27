<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# Generic V2 and Server Profiles

Non-Magento `Ꙩ` projects use `GenericProfile` and `ServerProfile` (both using default `slot1_suffix: "⛯"`, yielding `<PREFIX> ⛯` for Slot 1).  

## Generic V2 Profile (`GenericProfile`)

`GenericProfile` (`scripts/Df/Harness/Idea/Profile/GenericProfile.py`, `profile_id: "generic"`, `priority: 100`) handles standard `Ꙩ` workspaces and standalone software repositories (`v2_software` profile):  
- Activation: detects any workspace with `ꘖ/` or a software deliverable repository under `Ⰿ/≻/♕/⛯` (including `software_deliverables_dir` overrides in `ꘖ/paths.json` and `code_repos`).  
- Macro: defines `df.c=../Ⰿ/≻/♕/⛯` when a standalone software repo exists.  
- Module and excludes: generates `<project_name>.iml` mounted on `file://$df.c$` with all `31` canonical `<excludePattern>` entries, and excludes `Ⰿ/≻/♕/⛯` from `.idea/_.iml`.  
- VCS integration: registers `$df.c$` in `.idea/vcs.xml` (alongside `$PROJECT_DIR$` when root `.git` exists).  

## Server Fleet Profile (`ServerProfile`)

`ServerProfile` (`scripts/Df/Harness/Idea/Profile/ServerProfile.py`, `profile_id: "server"`, `priority: 50`) handles multi-host server workspaces such as `C:/work/p/df-servers` (`prefix: 𝐒`):  
- Activation: activates when server directories exist under `Ⰿ/≻/♕/⛯/𝐒/` (and when no website roots are present, unless `.idea/.properties` explicitly declares `df.s` or `df.s.*` macros for a hybrid project).  
- Macros: defines base macro `df.s=../Ⰿ/≻/♕/⛯/𝐒` plus one sanitized child macro `df.s.<host>=${df.s}/<rel>` per discovered server root (collision-safe via `_2`, `_3` suffixes).  
- Modules and `flattenModules`: emits one `<host>.iml` module per server root mounted on `file://$df.s.<host>$` with all `31` canonical `<excludePattern>` entries, excludes `Ⰿ/≻/♕/⛯/𝐒` from `.idea/_.iml`, and sets `flattenModules="true"` in `ProjectViewState` inside `workspace.xml` whenever dotted module names (such as `5.9.188.84`) exist.  
- VCS integration: registers every server root containing `.git` (`$df.s.<host>$`) in `.idea/vcs.xml`.  
