<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# Multi-Instance IntelliJ IDEA Standard for `Ꙩ` Projects

Every `Ꙩ` project uses a multi-window IntelliJ IDEA workspace consisting of `12` parallel project instances under `.idea/<slug>--1` through `.idea/<slug>--12`, sharing one `.idea/.properties` macro file and one root module `.idea/_.iml`.  
All generation, renaming, and auditing are automated by `WorkspaceGenerator`, `WorkspaceAuditor`, `InstanceXmlBuilder`, `WorkspaceXmlBuilder`, `PropertiesResolver`, and `JvmMacroVerifier` via `harness.py idea-detect`, `idea-audit`, and `idea-apply`.  

## Shared Project-Level Files

1. `.idea/.properties`: defines relative path macros resolved by the `df.idea` IntelliJ IDEA plugin relative to `.idea/` (for example `df.m=../Ⰿ/≻/♕/⛯/𝐖/⛯`, `df.c=../Ⰿ/≻/♕/⛯`, `df.s=../Ⰿ/≻/♕/⛯/𝐒`, and `df.s.<host>=${df.s}/<host>`).  
   - Keys must be clean single-line identifiers; `PropertiesResolver` rejects embedded control characters, undefined macro cycles, and unresolved `$MACRO$` tokens.  
1. `.idea/_.iml`: shared root module referenced by every instance via `$PROJECT_DIR$/../_.iml` in `.idea/modules.xml`.  
   - Must declare `<content url="file://$MODULE_DIR$">`.  
   - Must NEVER use `$MODULE_DIR$/..` because IntelliJ IDEA's `PathMacroUtil.getModuleDir` strips the trailing `.idea` segment automatically so `$MODULE_DIR$` already resolves to the project root.  
   - Excludes every separately mounted deliverable root (or its strict ancestor directory, such as `Ⰿ/≻/♕/⛯/𝐖` or `Ⰿ/≻/♕/⛯/𝐖/<domain>`) so files are never indexed twice across `_` and the stack module.  
   - Declares all `31` canonical `<excludePattern>` entries without redundant legacy `.git` or `ꘖ/data` `<excludeFolder>` tags.  

## Canonical `31` `<excludePattern>` Rules (`ꙮIJ.{58-66}`)

Both `.idea/_.iml` and every stack module `.iml` file MUST include all `31` canonical `<excludePattern pattern="..." />` entries defined in `IdeaModels.EXCLUDE_PATTERNS`:  
- Workspace and Git internals: `ꘖ`, `.git`.  
- Node.js and Python environments/coverage: `node_modules`, `node_modules.*`, `.venv*`, `*.egg-info`, `.tox`, `.nox`, `htmlcov`, `.coverage`, `.coverage.*`.  
- Build tool and frontend bundler caches: `.gradle`, `.cache`, `.parcel-cache`, `.turbo`, `.vite`, `.next`, `.nuxt`, `.svelte-kit`, `.eslintcache`, `*.tsbuildinfo`.  
- Playwright test outputs: `playwright-report`, `test-results`, `.playwright-mcp`.  
- Chromium/Electron and JVM dumps: `CachedData`, `Code Cache`, `GPUCache`, `CacheStorage`, `ScriptCache`, `Cache_Data`, `*.hprof`.  

## Per-Instance Files (`.idea/<slug>--<N>`)

Each instance `N` in `1..12` maintains isolated state under `.idea/<slug>--<N>/.idea/`:  
- `.idea/.name`: UTF-8 display title read by `df.idea` `DotIdeaProjectNameReader` (see Standardized Instance Display Names below).  
- `.idea/modules.xml`: registers `$PROJECT_DIR$/../_.iml` plus each active profile's `$PROJECT_DIR$/<Module>.iml`.  
- `.idea/externalDependencies.xml`: requires plugin id `df.idea` and forbids the retired id `tips.df.idea`.  
- `.idea/misc.xml`: enforces `<No SDK>` on `ProjectRootManager` by stripping `project-jdk-name` (such as `openjdk-22`), `project-jdk-type`, and `default="true"` while preserving unrelated components.  
- `.idea/inspectionProfiles/profiles_settings.xml` (and copied `Project_Default.xml` if present in `--1`): project inspection configuration.  
- `.idea/workspace.xml`: preserves existing user UI state while guaranteeing a unique `ProjectId` and unique `ChangeListManager` UUID across all `12` instances, setting `flattenModules="true"` in `ProjectViewState` whenever dotted module names (such as server hostnames) exist, and applying profile customizations via `BaseProfile.customize_workspace`.  
- `.idea/vcs.xml`: generated when profiles declare VCS roots (`$df.c$`, `$df.s.<host>$`) or root `.git` exists.  
- `.idea/icon.svg`: copied across instances when `--icon <path>` is supplied or `--1/.idea/icon.svg` already exists.  
- Optional `overrideFileTypes.xml`: if configured manually, edit only while `idea64.exe` is closed so IntelliJ IDEA does not overwrite it on exit.  

## Standardized Instance Display Names (`§4`)

Every `Ꙩ` instance `.idea/<slug>--<N>/.idea/.name` MUST follow the exact slot title format computed by `IdeaModels.format_instance_title(prefix, slot, slot1_suffix)`:  
- Slot `1`: `<PREFIX> ⛯ 𝐌` (`\u26ef \U0001d40c`) for Magento 2 projects, or `<PREFIX> ⛯` for non-Magento projects (extensible via `BaseProfile.slot1_suffix`).  
- Slot `2`: `<PREFIX> Plans`.  
- Slot `3`: `<PREFIX> ꙮ ≺`.  
- Slot `4`: `<PREFIX> ꙮ ≻`.  
- Slot `5`: `<PREFIX> ꙮM ≺`.  
- Slot `6`: `<PREFIX> ꙮM ≻`.  
- Slot `7`: `<PREFIX> 🕮 1`.  
- Slot `8`: `<PREFIX> 🕮 2`.  
- Slot `9`: `<PREFIX> 🕮 3`.  
- Slots `10`, `11`, `12` (and higher): `<PREFIX> 10`, `<PREFIX> 11`, `<PREFIX> 12`.  

Representative standardized examples from migrated projects:  
- `NGP`: `NGP ⛯ 𝐌`, `NGP Plans`, `NGP ꙮ ≺`, `NGP ꙮ ≻`, `NGP ꙮM ≺`, `NGP ꙮM ≻`, `NGP 🕮 1`..`3`, `NGP 10`..`12`.  
- `ML` (`m/latest`): `ML ⛯ 𝐌`, `ML Plans`, `ML ꙮ ≺`, `ML ꙮ ≻`, `ML ꙮM ≺`, `ML ꙮM ≻`, `ML 🕮 1`..`3`, `ML 10`..`12`.  
- `𝐒` (`df-servers`): `𝐒 ⛯`, `𝐒 Plans`, `𝐒 ꙮ ≺`, `𝐒 ꙮ ≻`, `𝐒 ꙮM ≺`, `𝐒 ꙮM ≻`, `𝐒 🕮 1`..`3`, `𝐒 10`..`12`.  
- `P.H` (`provision`): `P.H ⛯`, `P.H Plans`, `P.H ꙮ ≺`, `P.H ꙮ ≻`, `P.H ꙮM ≺`, `P.H ꙮM ≻`, `P.H 🕮 1`..`3`, `P.H 10`..`12`.  

## Interactive Prefix Protocol (`§5`–`§6`) and Safe Renaming

1. The user supplies the short prefix (`--title-prefix`) when migrating a project to `Ꙩ`.  
1. If `--title-prefix` is omitted and no standardized prefix already exists in `.idea/<slug>--<N>/.idea/.name`, `WorkspaceGenerator.apply` returns `valid: false` with `prefix_required: true`.  
1. When `prefix_required: true` occurs during an interactive session, invoke `ask_question` to request the user's preferred short prefix instead of guessing.  
1. Only when the user explicitly authorized autonomous work without questions may the agent pass `--auto-title-prefix` to derive a short uppercase prefix via `IdeaModels.derive_auto_prefix`.  
1. To standardize `.idea/.name` titles on an already configured workspace without touching any `.xml` or `.iml` files, run `harness.py idea-apply <project> --title-prefix <PREFIX> --rename-only` and verify with `harness.py idea-audit <project> --strict-names`.  

## Live JVM Macro Verification (`JvmMacroVerifier`)

Passing `--jvm-check` to `idea-audit` or `idea-apply` executes `JvmMacroVerifier` against the locally installed IntelliJ IDEA JBR (`java.exe`, `javac.exe`, `jps-model.jar`) and `df-idea.jar` (`idea.plugin.path` in `%APPDATA%/JetBrains/IntelliJIdea*/idea.properties`).  
It compiles and runs a transient in-memory verifier calling `PathMacroUtil.getModuleDir` on `.idea/_.iml` and `df.idea`'s actual property expansion on `.idea/.properties`, proving that IntelliJ IDEA resolves `MOD_DIR` to the exact project root and expands every declared macro (`df.m`, `df.c`, `df.s`, `df.s.<host>`) to an existing directory on disk.  
