<!-- 2026-10-11 "Extract self-contained .agents toolkit, deterministic validation CLI, and rule architecture from wayse.pt": https://github.com/dmitry-ai/harness/issues/2 -->  
<!-- 2026-10-14 "Implement /upwork-init onboarding workflow, CDP job extraction, A.A/A.F delegation, and Folders tree registration": https://github.com/dmitry-ai/harness/issues/3 -->  
<!-- 2026-10-15 "Eliminate redundant subagent searches with HTTP evidence caching, structured Analysis.json workflow, and in-chat resume": https://github.com/dmitry-ai/harness/issues/4 -->  
<!-- 2026-10-31 "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow": https://github.com/dmitry-ai/harness/issues/26 -->  
# Environment and Interface

<!-- 2026-10-17 "Add /upwork-cleanup skill and cross-platform empty project pruner with timestamped audit logs": https://github.com/dmitry-ai/harness/issues/8 -->  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
`/upwork-cleanup` is the shared skill for cleaning up empty auto-created projects across enabled environments and instances declared in `../runtime.json`.  
The internal command `upwork_project.py cleanup --platform codex` (or `antigravity`) shows a dry-run preview; `--apply` removes registrations across active enabled instances and emptied Folders branches while skipping disabled instances/environments.  
<!-- 2026-11-26 "Compute upwork-cleanup age from lifecycle activity and scan disabled history stores": https://github.com/dmitry-ai/harness/issues/307 -->  
<!-- 2026-11-26 "Persist cleanup audit manifests and metadata headers aligned with FILE-3": https://github.com/dmitry-ai/harness/issues/308 -->  
Criterion: latest lifecycle activity (`effective_activity_at = max(created_at, workflow.stages.finalize.time, renamed_from[*].at, handed_off_conversation, latest_journal_pair)`) strictly older than 72 hours, zero conversations across all declared local instances (including read-only scanning of readable local databases of temporarily disabled instances) matched by project ID or working directory (both current `root` and `renamed_from` paths), and no post-initialization deliverables (`result/`, `Letters/`, `Ⰿ/≻/♕/🖂`) or multi-turn journal steps beyond initial `/upwork-init`.  
Unknown conversation history blocks deletion of the corresponding project.  
Projects with confirmed conversations are excluded from legacy `/upwork-init` provenance warnings: they are counted in `preserved` and `discovery.excluded_with_conversations`, and reported to the user only in the total preserved count.  
A closed required Codex profile yields `pending` without queuing a deferred deletion; re-run the command after opening that profile.  
A partial deletion records a minimal `cleanupHold` until the next run, which finishes native cleanup and removes bindings from the shared catalog.  
All of `proposals/daily` remains untouched on disk; its `ꘖ/data/projects.json` serves as the historical job index.  
For new `init` runs, the exact creation timestamp is stored in `ꘖ/project.json:created_at`; re-running `init` preserves it.  
On every `cleanup --apply` run, an immutable sidecar audit manifest is written to `AI/harness/Ⰿ/≺/Logs/Cleanup/☰/YYYY/MM/DD--HH-mm.json` with `metadata`, `removed_projects` (`root`, `job_id`, `project_id`, base64 registration/Folders rollback snapshots, `created_at`, `effective_activity_at`, `age_basis`, `conversations`), and `projects` summaries.  
Before publishing the final `/upwork-cleanup` response, write it to a UTF-8 scratch file under `ꘖ/data/scratch/` and record it via `cleanup-report --answer-file <scratch> --consume-input [--manifest <path>] [--project <root>] --platform <platform>` (in tracked workspaces, also run `answer-prepare` per `FILE-3`).  
<!-- 2026-11-20 "Wire V2 filesystem layout across Harness runtime subsystems and shared projections": https://github.com/dmitry-ai/harness/issues/101 -->  
<!-- 2026-11-20 "Replace V2 verbal directory names with Ⰿ/♕/♙ symbols and add Antigravity hook runner": https://github.com/dmitry-ai/harness/issues/103 -->  
The command saves the full text to `AI/harness/Ⰿ/≺/Logs/Cleanup/☰/YYYY/MM/DD--HH-mm.md`, prepending a tab-indented Harness JSON metadata header (`Time` in `Europe/Istanbul`, `Project`, `Journal`, `Agent`, `Trace`, and `Trace["Cleanup Manifest"]`), and returns the clean `answer` field for chat publication.  
Multiple reports or manifests within the same minute receive suffixes `--2`, `--3`, etc.; prior logs are never overwritten.  

The user starts with `/upwork-init <URL>` and continues with ordinary messages in the same chat.  
<!-- 2026-10-16 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
Work on the same directory may be resumed in a new chat of the other platform, including semi-manual proposal preparation under a separate instruction.  
All commands below are executed by the agent; Python 3.12+ is required, with dependencies listed in `requirements-agent-tools.txt`.  
<!-- 2026-10-31 "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare": https://github.com/dmitry-ai/harness/issues/27 -->  
General entry point: `python <scripts>/harness.py <command> --help` (`upwork_project.py` remains a backward-compatible alias).  
<!-- 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811 -->  
<!-- 2026-12-30 "Fix single-target limitation in code-outline CLI": https://github.com/dmitry-ai/harness/issues/1413 -->  
Use `harness.py code-outline <module_or_path[:Class]> ... [--repo <dir>] [--format text|json]` to inspect public AST signatures, dict keys, and `CODE-4` budgets across one or more targets without full-file reads, and `harness.py evidence-excerpt <path_or_url> [--project <dir>] [--query <q>] [--max-chars 1200] [--format text|json]` to extract title, `#anchors`, and a bounded slice from saved `ꘖ/KB/Evidence` captures.  
<!-- 2026-10-15 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
<!-- 2026-11-19 "Wire project path overlays across Harness subsystems with paths CLI and regression tests": https://github.com/dmitry-ai/harness/issues/96 -->  
<!-- 2026-11-23 "Delegate subagent model selection to parent agents and remove hardcoded outdated models": https://github.com/dmitry-ai/harness/issues/133 -->  
A single shared library services declared agent environments and instances; workspace root, daily directory, environments, per-instance `enabled` toggles, `system_paths`, subagent selection policy, and time zone are defined in [runtime.json](../runtime.json) (schema v2), while filesystem roots, tool binaries, central stores, relocations, platform layouts, and project topology profiles live in [paths.json](../paths.json) (`R`, schema v1) using `${VAR}` and `%ENV%` template variables.  
<!-- 2026-11-19 "Wire project path overlays across Harness subsystems with paths CLI and regression tests": https://github.com/dmitry-ai/harness/issues/96 -->  
<!-- 2026-11-20 "Wire V2 filesystem layout across Harness runtime subsystems and shared projections": https://github.com/dmitry-ai/harness/issues/101 -->  
<!-- 2026-11-20 "Replace V2 verbal directory names with Ⰿ/♕/♙ symbols and add Antigravity hook runner": https://github.com/dmitry-ai/harness/issues/103 -->  
<!-- 2026-11-21 "Wire automatic journal upgrade and bucketed step resolution across Harness subsystems": https://github.com/dmitry-ai/harness/issues/109 -->  
<!-- 2026-11-22 "Add declarative similar_projects registry groups and project overlay resolution": https://github.com/dmitry-ai/harness/issues/122 -->  
<!-- 2026-11-22 "Enforce similar-project parity in turn lifecycle gates and Antigravity hooks": https://github.com/dmitry-ai/harness/issues/123 -->  
Individual projects may override or extend variables, paths, tools, `code_repos`, `similar_projects`, and external `linked_roots` via a local overlay (`R+`) at `.agents/paths.json`, `_/ꘖ/paths.json`, or `ꘖ/paths.json` (in addition to named `similar_projects` groups and `affiliated_paths` declared centrally in `paths.json`), with versioned filesystem profiles (`fs_version: 1` for legacy `V1` layouts and `fs_version: 2` for `O` / `V2` layouts using `🕮/`, `ꙮ/{≻,≺}`, and `Ⰿ/{≻,≺}`) and independent journal versioning (`journal_version`: `1` legacy `req`/`res`, `2` flat `≻`/`≺`, `3` `O-ꙮ` 20-entry subfolders `1–20`, `21–40`, …); `paths [<project>] [--expand <template>] [--check]` inspects and validates `R` and all discovered `R+` overlays, and `journal-upgrade <project> [--journal <dir>] [--dry-run]` upgrades `ꙮ` to `O-ꙮ` (`journal_version: 3`, also executed automatically on the next project operation without altering `V1` paths outside `ꙮ`).  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
Pass `--platform <env>` to every operation; omitting the flag preserves Antigravity compatibility.  
Codex resolves active instances from `CODEX_HOME`, or accepts an explicit `--codex-profile <id>` or `--instance <id>` (usable across platforms).  
`instances [--platform <env>] [--instance <id>] [--conversation <uuid>] [--only-enabled]` inspects configured environments, per-instance `enabled` status, and exact `system_paths` to support usage-limit handoffs and cross-instance audits (`metrics [--conversation <uuid>] [--instance <id>]`).  
On `extract`, `--profile` continues to select the extraction profile.  
The configured `platforms.codex.registration_profile` is used only when registering from an environment without `CODEX_HOME`; reading native evidence remains bound to an explicitly known profile.  
Platform adapters live in `agent_tools/platforms`, while domain logic, KB, journaling, stages, and context export are shared.  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
`doctor` reports the version digest across all static tools, rules, and references, along with configured environments/instances and launch parameters.  
An unchanged static `doctor` result may be reused; the selected browser tab, active model, and actual rule loading are verified separately per session.  
<!-- 2026-11-02 "Replace per-profile Harness projections with shared native connections": https://github.com/dmitry-ai/harness/issues/35 -->  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
`install-global` connects all enabled Antigravity and Codex instances declared in `runtime.json` to shared native sources (skipping disabled instances unless selected explicitly via `--target-profile`).  
Repeat `--target-profile A6 --target-profile C2` for a pilot; `--platform` and `--codex-profile` continue to identify the executing session.  
<!-- 2026-11-21 "Add idempotent Antigravity PreInvocation turn-begin hook and dry-run flag": https://github.com/dmitry-ai/harness/issues/116 -->  
Antigravity profile manifests inherit `platforms/antigravity/{rules,skills,agents}.json`, global `hooks.json` synchronizes `platforms/antigravity/hooks.json` (including `PreToolUse` gates and `final-turn-gate` `PreInvocation` + `Stop` handlers), and only exact plain legacy Harness entries are retired.  
Codex profile skill directories link to the original skill folders; individual `agents/<name>.toml` file symlinks point at `platforms/codex/agents`, and a compact personal `AGENTS.md` block loads `platforms/codex/AGENTS.md`.  
The installer removes only its exact receipt-owned former role configuration block, preserving later personal settings and refusing edited same-name roles.  
Unrelated personal instructions, skill folders, TOML tables, manifest entries and hooks are preserved; unrecognized edits or wrong-target links return a conflict before mutation.  
`install-global --check` verifies shared sources and selected profile connections without creating locks, receipts or files (`valid: false`, exit code `2` when migration is needed).  
Its `verification: filesystem-only` does not establish model-context delivery or live hook execution; test a fresh chat separately.  
<!-- 2026-11-20 "Wire V2 filesystem layout across Harness runtime subsystems and shared projections": https://github.com/dmitry-ai/harness/issues/101 -->  
Profile backups and ownership live centrally under Harness `ꘖ/data/native-profiles`; repeated installation is idempotent and failed writes attempt a guarded rollback.  
The legacy Antigravity-only Python installation API remains available and `doctor` checks those global connections as `global_customizations`.  
<!-- 2026-11-01 "Install and verify Harness global customizations in every configured Antigravity profile (A0, A6)": https://github.com/dmitry-ai/harness/issues/33 -->  
Each Antigravity profile has its own `USERPROFILE` and thus its own global configuration: a manifest present in one profile does not load rules in another.  
<!-- 2026-10-15 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
<!-- 2026-11-02 "Replace per-profile Harness projections with shared native connections": https://github.com/dmitry-ai/harness/issues/35 -->  
`build-native [--root <root>] [--check]` builds or verifies the shared platform definitions and the selected project's instruction loader from canonical rules and `runtime.json`.  
Both `build-native` and `install-global` publish shared definitions through the same central ownership receipt and installation lock; project receipts own only project files.  
An existing project receipt relinquishes its former shared-definition entries without deleting the shared files.  
Python code is never copied into projects.  
The build retains the selected project's root `AGENTS.md` and compatible native `developer_instructions` while generating platform definitions once in the shared checkout.  
It never creates project `SKILL.md` wrappers or project role copies; owned legacy projections are retired only by exact receipt hash, with immutable backups.  
Other projects are not scanned or changed: their owned copies retire during their next explicit `configure` or `build-native` operation.  
The primary chat model and effort are chosen in the UI; `build-native` does not hardcode them.  
<!-- 2026-10-23 "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader": https://github.com/dmitry-ai/harness/issues/16 -->  
`AGENTS.md` is created when `build-native` runs prior to a new chat so the new session reads the ready file.  
`build-native --check` only verifies presence and currency without writing.  
Unrelated TOML sections are preserved.  
Managed files are guarded by SHA-256 digests in `ꘖ/data/native-config.json`; an unrecognized manual edit raises a conflict instead of being overwritten.  
<!-- 2026-10-17 "Enforce complete client attachment ingestion, verbatim media transcription, and intake-drain staging": https://github.com/dmitry-ai/harness/issues/7 -->  
Changing the set of rule paths, roles, or `runtime.json` requires running `build-native`, then `build-native --check`, and starting a new chat; edits to the body of existing rule files are read live from their canonical paths.  

Detailed command order, stages, and source rules are in [workflow.md](../skills/upwork-init/references/workflow.md).  
<!-- 2026-10-31 "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare": https://github.com/dmitry-ai/harness/issues/27 -->  
Exit codes of `harness.py` / `upwork_project.py`: `0` — operation succeeded; `1` — input, structure, or runtime failure; `2` — validation, browser-check requirement (`browser_check_required: true`), or publication requires action.  
JSON output always includes the full `diagnostics` list rather than stopping at the first error.  
File existence and a green validator do not prove substantive truth or a completed analysis.  

<!-- 2026-10-14 "Implement /upwork-init onboarding workflow, CDP job extraction, A.A/A.F delegation, and Folders tree registration": https://github.com/dmitry-ai/harness/issues/3 -->  
# Creation and Continuation

<!-- 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545 -->  
`inspect URL --output <new-dir>/source.json [--tab-id <ID>] [--session-id <ID>] [--chrome-profile <name>] [--profile-directory <dir>] [--browser-context-id <id>]` reads the explicitly selected browser tab once, isolating named Chrome profiles via verified `browserContextId` when specified.  
The snapshot records `observed_at`, `coverage`, available client history, and errors; `history_complete=false` must never be interpreted as complete history.  
Attachments are saved alongside the snapshot subject to filename, host, and size guards and credential stripping across redirects.  
`init URL --from-json source.json --domain <domain-or-topic> --date YYYY-MM-DD` performs no browser requests.  
The date is the initial request date in `Europe/Istanbul`; website ownership is never established by the folder name.  
`--site-hypothesis site.json` supplies a separate DOC-2 hypothesis containing `id`, `essence`, `for`/`against`, `probability_percent`, and `assessment_basis`.  
Each argument entry contains `argument`/`source`/`quote`; absence of contrary evidence is documented via `counterevidence` per the contract below.  

<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
<!-- 2026-11-28 "Update /upwork-init rules and docs for .md and non-www URLs": https://github.com/dmitry-ai/harness/issues/418 -->  
`init` creates a `v2_upwork` (`fs_version: 2`, `journal_version: 3`) project by default (while preserving existing `fs_version: 1` projects and keeping `readme.md` on standalone non-Upwork V2 repositories), creating `.md` (`# <title>\nhttps://upwork.com/jobs/<id>\n`), `🕮/Project.md` (legacy `KB/Project.md`), `Ⰿ/{≻,≺}`, `ꘖ/KB`, `ꙮ/{≻,≺}`, an immutable SHA-256 snapshot, hash-verified attachment copies, and the shared native manifest.  
Re-running the internal operation preserves the sequence number, manual documents, and IDs; normal continuation never re-runs `init`.  
An active daily project is registered under `Upwork / Proposals / YYYY / MM / DD`, verifying `project_id`, `folder_id`, and `folder_path`.  
<!-- 2026-10-15 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
In Codex, registration uses Shared-Projects via the UI helper: `shared_id`, the shared catalog/assignment, and `profiles` with distinct native C1/C2 IDs.  
No direct writes are made to `catalog.json`, legacy `ui-folders.json`, or Codex SQLite stores.  
Initial native creation may wait for source-profile folder trust: `complete=false`/`status=pending` is saved in `ꘖ/data/registrations.json`, and `register` is retried until confirmed.  
Secondary profiles are populated only after observing a genuine source registration.  
`register <project>` completes registration alone while preserving IDs, settings, and conversations.  
`configure <project>` merges manifest bindings and updates generator-owned projections while preserving user sources and settings.  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
Standard `init`/`register` target enabled platforms in `runtime.registration.targets` and all enabled Antigravity instances; `--platform` marks the executing environment, while `--target` on `register` repairs a single platform registration.  
`complete` refers to the active environment and `all_registered` to all configured registration targets; a secondary error or pending state is saved for retry and does not block work in the active environment.  
Shared `registration.py` validates the name, root, folder, and native IDs, records `intent` prior to the call and the attempt/outcome afterward; `last_success` preserves prior confirmed IDs if a later retry fails.  
A manual mismatched title is never silently renamed: a conflict reports both the expected and actual values.  
`configure` merges mandatory Antigravity manifest entries with existing ones.  
<!-- 2026-10-17 "Enforce complete client attachment ingestion, verbatim media transcription, and intake-drain staging": https://github.com/dmitry-ai/harness/issues/7 -->  
The shared workspace loader directs the agent to read the project's local rules and `rules.json` path entries; a local `developer_instructions` key is written only when a manual override already exists, preserving its text, and otherwise parent instructions are inherited.  
All other TOML keys are preserved, and any verified tool-owned `CODEX.md` is retired.  
Duplicate rule paths are deduplicated; `inherits`/`include_only`/`exclude` selectors currently require explicit resolution and return a diagnostic error rather than an incomplete projection.  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
`configure --check` validates bindings for all configured environments and project projection currency without writing.  
Legacy standard `context.json` files are upgraded to `draft-or-final` selection while archiving the original bytes in `config-history`; custom user configurations are left untouched.  
`--no-register` is reserved for isolated testing, never for real analysis.  

`status <project>` reads the agent KB, file hashes, registered questions, and workflow stages.  
<!-- 2026-10-16 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
`scope=initial_analysis` explicitly bounds the meaning of stage statuses; `proposal_artifacts` lists existing `draft`/`final`/previous snapshot files separately.  
`ꘖ/data/continuation.md` records the current instruction, working files, and next step for cross-platform handoff; its presence does not certify proposal readiness.  
<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
During semi-manual proposal work, read the exact journal and user-indicated deliverables (`Ⰿ/≻/♕/🖂/Letters/**` or legacy `result/**`), snapshot any existing `draft.md` with `snapshot_draft.py`, and execute the specific instruction.  
No new automated proposal stages are added; switching UI platforms does not require re-running `inspect`/`init` or re-collecting evidence.  
`resume <project> --reason <reason> [--request-file <exact-text>]` verifies the prior snapshot, records continuation state, and updates `Progress.md` inside the agent KB without reading `Context.md`.  
<!-- 2026-10-15 "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation": https://github.com/dmitry-ai/harness/issues/6 -->  
`adopt-requests <project> --conversation <UUID>` imports the exact user messages for the job from the active platform's local native store (`USER_INPUT` in Antigravity or user messages in Codex).  
Unsupported store formats are diagnosed without reconstructing text from summaries; history from the other platform and prepared responses are preserved.  
`stage` accepts explicit `--input`/`--output` paths; any change to their hashes marks downstream stages stale.  
An unfinished legacy project is never declared complete merely because `Analysis.json` exists.  

# Research and Evidence

<!-- 2026-10-18 "Enforce pre-registered experiment plans, claim-to-test alignment, native reviewer provenance, and executor metadata verification": https://github.com/dmitry-ai/harness/issues/10 -->  
A question specification contains `id`/`question`/`impact`/`done_when`/`inputs`/`outputs`/`requirements`; see [question.example.json](../skills/upwork-init/references/question.example.json).  
`question-add`, `question-claim`, `question-finish`, `question-handoff`, and `question-search` enforce a single owner, record results or gaps, and require a method change after three empty searches.  
This is a coordination registry rather than a hook intercepting built-in `search_web`; the agent follows it in the UI.  
A.A/A.F invocations receive exact existing input paths, a bounded write scope, and an explicit completion criterion.  
Deterministic scripts compare bytes, hashes, and JSON pointers; A.A evaluates causation and meaning; A.F extracts and structures data where model judgment is needed.  

<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
<!-- 2026-10-31 "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare": https://github.com/dmitry-ai/harness/issues/27 -->  
<!-- 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545 -->  
`collect <project> --plan <JSON> [--browser auto|always|never] [--chrome-profile <name>] [--browser-context-id <id>]` performs batch GET and browser DOM observations and extractions; when writing to an existing report in `ꘖ/KB/Evidence/*.json`, it merges prior `results` without losing earlier observations.  
<!-- 2026-11-16 "Isolate public DOM captures in chrome-headless-shell, enforce fail-closed primary Chrome profile verification, and block loopback CDP bypasses": https://github.com/dmitry-ai/harness/issues/80 -->  
<!-- 2026-11-21 "Add compact evidence-query command and unify collect-http CLI flags": https://github.com/dmitry-ai/harness/issues/118 -->  
<!-- 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545 -->  
`collect-http <project> [<URL> ...] [--url <URL> ...] [--profile|--extract-profile html|shopify|tracking|document|auto] [--browser auto|always|never] [--session-id <id>] [--chrome-profile <name>] [--browser-context-id <id>] [--cdp-port <port>]` performs single-URL or multi-URL batch observations (accepting both positional `<URL>` and repeatable `--url <URL>`) and, under `--browser auto` when HTML returns `401`/`403`/`429`, `word_count: 0`, or an anti-bot/JS challenge (`browser_check_required: true`), automatically falls back to a managed ephemeral `chrome-headless-shell` instance (`--remote-debugging-port=0`) for `scope="public"` (never touching the user's live Chrome without an explicit `--session-id` or explicit `--chrome-profile` / `--browser-context-id`).  
<!-- 2026-12-24 "Document multi-profile Harness M-2A anchor isolation and --bind-anchor-tab": https://github.com/dmitry-ai/harness/issues/903 -->  
`collect-browser <project> [<URL> ...] [--url <URL> ...] [--profile|--extract-profile html|shopify|tracking|document|auto] [--session-id <id>] [--chrome-profile <name>] [--browser-context-id <id>] [--cdp-port <port>]` captures post-JS DOM for one or more URLs in an isolated `chrome-headless-shell` context for `scope="public"`, or inside the verified primary (`Default`) or explicitly selected named Chrome profile (`--chrome-profile` / `--browser-context-id`, verified via per-profile `M-2A` `Harness` anchors with `M-2B` sentinel fallback and `GuardedCdp` fail-closed guards) when `--session-id` or an explicit profile selector is supplied, opening a hidden/background session target without ever hijacking existing open user tabs; `browser-anchor [--session-id <id>] [--chrome-profile <name>] [--bind-anchor-tab <tab>] [--init-sentinel-tab <tab>]` checks `M-2A`/`M-2B` verification status, binds a live `Harness` extension anchor's `profileDirectory` in `chrome.storage.local`, or initializes an isolated per-profile `M-2B` sentinel on an explicit tab.  
<!-- 2026-11-21 "Add compact evidence-query command and unify collect-http CLI flags": https://github.com/dmitry-ai/harness/issues/118 -->  
`evidence-query <project> [<URL> ...] [--url <URL> ...] [--anchors] [--grep <pattern>] [--context-lines <N>] [--max-matches <N>]` inspects saved `ꘖ/KB/Evidence/HTTP` observations without loading full `extracted-*.json` files into model context, returning compact JSON per observation (`status`, exact `<title>`, `h1`, semantic `#anchor` list and heading-to-anchor index under `--anchors`, compact `#LC1..#LCN` range for GitHub source blobs, and multi-line verbatim paragraph/line windows with section or line anchors around `--grep` matches).  
[collection.example.json](../skills/upwork-init/references/collection.example.json) is illustrative: `example.invalid` is not a real source.  
<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
Extraction profiles: `html` (title/meta/meta_all/canonical/text/sections/anchors/links/JSON-LD), `shopify` (public JSON plus a deterministic `summary` across object arrays: `record_count`, `timestamp_ranges`, `field_counts`), `tracking` (identifiers and literal JSON), and `document` (text/PDF/DOCX with Markdown formatting, plus `summary` for JSON).  
`extract <project> <observation> --profile <name>` re-extracts from a saved response without making a new HTTP request.  
`extract-file <project> <project-relative-path> --profile document` saves the extraction alongside the source file's SHA-256 digest.  
<!-- 2026-10-17 "Enforce complete client attachment ingestion, verbatim media transcription, and intake-drain staging": https://github.com/dmitry-ai/harness/issues/7 -->  
<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
`sync-attachments <project> [--media-descriptions <JSON|->] [--no-fetch-videos]` synchronizes all client attachments into both the root `source/` folder and `ꘖ/KB/Evidence/Attachments/`, extracting verbatim Markdown of documents (PDF, DOCX, TXT, MD, etc.), video transcripts (including Loom), and image descriptions into both knowledge bases (`🕮/Project.md` / legacy `KB/Project.md` and `ꘖ/KB/{Project,Projects,Evidence}.md`).  
Complete raw responses and metadata stay in `Evidence`; selected excerpts may be passed to a model.  
Distinct URLs, headers, scopes, or contexts produce distinct cache keys; secret header values are redacted from saved metadata.  
By default, successful responses are cached for 24 hours and errors for up to 5 minutes; `refresh_reason` records the reason for forcing a fresh capture.  
HTTP 403/404 is a completed observation of unavailability, not a reason for blind retries.  
An extraction failure preserves the pointer to the saved raw response so another profile or validator can inspect it.  
<!-- 2026-10-20 "Implement /df-article and /df-proposal client-text skills, AI-slop linter, scoped baseline diffs, and semantic § rendering": https://github.com/dmitry-ai/harness/issues/13 -->  
<!-- 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545 -->  
Post-JS DOM is captured via the separate `capture-dom` command for an exact URL, explicitly chosen `tab-id`, `--session-id` from `runtime.json → text.browser.sessions`, and optional explicit `--chrome-profile` / `--browser-context-id`, after verifying the browser profile and without navigating; an unknown HTTP status remains unknown.  
The GET collector does not execute JavaScript; static tracking markup does not prove runtime execution, and a product JSON endpoint is not a merchant feed.  

<!-- 2026-10-18 "Enforce pre-registered experiment plans, claim-to-test alignment, native reviewer provenance, and executor metadata verification": https://github.com/dmitry-ai/harness/issues/10 -->  
# Analysis Contract

New publications require `schema_version: 3`: first-class `facts`, knowledge type/status, observation scope, primary `evidence`, versioned `derived_from`, and `missing_checks`.  
The exact contract and method boundaries are defined in [evidence-contract.md](../skills/upwork-init/references/evidence-contract.md).  
Readable legacy v1/v2 files are used only for diagnostics and recovery, without automatic promotion to `verified`.  
[analysis.example.json](../skills/upwork-init/references/analysis.example.json) and its companion `source`/`observation` files are explicitly synthetic offline fixtures, never client facts.  

`save-analysis <project> --candidate <JSON|-> [--expected-sha256 <current-hash>]` validates structure and primary provenance and archives history; updating an existing JSON file requires its current SHA-256.  
`render-analysis <canonical ꘖ/KB/Analysis.json> [--output <Markdown>]` validates v3 and evidence and preserves prior publications; manual edits to a rendered file save the candidate separately and report a conflict.  
`validate-analysis <JSON> --format json --evidence` reads and diagnoses legacy schemas as well; `--render` enforces full new-publication requirements.  
<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
Hypotheses in `causes` and `misconceptions` record alternatives and a discriminating check; unverified hypotheses with an empty `against` list are capped at `probability_percent <= 75`; in verified `observation`/`client_report` claims, every standalone number in `essence` must be backed by primary quotes or calculations; recommendations require applicability conditions and a result verification criterion; `high`/`critical` impact requires versioned grounds.  
`percent_change` calculations are verified with exact `Decimal` arithmetic against source numbers, identical units, an explicit formula, and rounding; expert percentages are not measurements.  

`prepare-experiment <project> --spec <JSON|->` freezes the experiment plan before observation, including disconfirming criteria.  
`record-experiment <project> --spec <JSON|->` records an immutable experiment run, real artifacts, native actions, conditions, and outcome; it never executes browser actions or code from the specification.  
Assertions evaluate raw saved artifacts: an outcome that fails the expected criteria cannot be turned into `verified` by prose in a report.  
Amending criteria creates a new plan version via `--amendment-of`/`--amendment-reason` and requires fresh observations; failed or inconclusive runs remain in history.  
`question-finish` accepts `--results <JSON|->` for each requirement, including specific unavailable checks; a qualified result is valid.  

<!-- 2026-10-15 "Detect Upwork client intermediation and unidentified target websites with managed Red Flags blocks": https://github.com/dmitry-ai/harness/issues/5 -->  
`red_flags` references `identity` claims; criteria and statuses are in [Red Flags](../skills/upwork-init/references/workflow.md#red-flags).  
<!-- 2026-10-17 "Detect Upwork client intermediation and unidentified target websites with managed Red Flags blocks": https://github.com/dmitry-ai/harness/issues/5 -->  
<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
<!-- 2026-11-28 "Update /upwork-init rules and docs for .md and non-www URLs": https://github.com/dmitry-ai/harness/issues/418 -->  
Rendering places active risks at the top of the report and synchronizes the markerless level-1 `# Red Flags` section (`## Посредник` / `## Сайт не установлен`) at the end of `.md` (with fallback to historical V2 `readme.md`) while preserving authored text and history.  

<!-- 2026-10-18 "Enforce pre-registered experiment plans, claim-to-test alignment, native reviewer provenance, and executor metadata verification": https://github.com/dmitry-ai/harness/issues/10 -->  
# Substantive Audit and KB

Internal agents use `ꘖ/KB` and primary evidence; `Context.md` remains an external export.  
<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
`prepare-review <project> --parent <UUID> --spec <JSON|-> --response-file <text|->` freezes the current requests, exact response bytes, claim map, KB digests, and Evidence, verifying that all standalone numbers in `response_excerpt` are backed by primary sources.  
<!-- 2026-11-24 "Enforce single falsifier review default and block duplicate send_message reports": https://github.com/dmitry-ai/harness/issues/226 -->  
The `risk`/`basis`/`request_scope`/`task_flags`/`claim_ids`/`claims` specification has no default `routine` and defaults `significant` packages to `review_mode: "falsifier"`; see the `schema_version: 2` report example in [review.example.json](../skills/upwork-init/references/review.example.json).  
The tool recomputes the minimum risk category from the types of new claims; significant conclusions default to one adversarial A.A auditor in `review_mode: "falsifier"` (escalating to two independent A.A auditors on `disproved_claims`, `needs_changes`, or prior significant findings), while a routine restatement requires proven unchanged grounds.  
The auditor receives the package, sources, and response candidate without a desired verdict, one-sided JSON template, or another auditor's report.  
<!-- 2026-11-18 "Externalize agent environments and per-instance system paths into runtime.json": https://github.com/dmitry-ai/harness/issues/86 -->  
<!-- 2026-11-24 "Enforce single falsifier review default and block duplicate send_message reports": https://github.com/dmitry-ai/harness/issues/226 -->  
Across configured environments, the auditor first runs `review-input` to obtain a neutral `report_contract` listing all valid outcomes and exact `package`/`package_sha256`; in Codex this also binds an encrypted spawn assignment to the package.  

<!-- 2026-11-24 "Enforce single falsifier review default and block duplicate send_message reports": https://github.com/dmitry-ai/harness/issues/226 -->  
The authored schema v2 JSON report includes `package` and `package_sha256` and covers the five stages, `kb_consistency`, `response`, and either `disproved_claims` (default `review_mode: "falsifier"`) or per-claim `claim_reviews` (`standard` escalation: method, alternatives, limitations, falsification, and raw-vs-criteria alignment, with every standalone number in an approved `supported` claim and `response_excerpt` confirmed in `observed` or `tested_claim`).  
An independent auditor operates strictly read-only inside the current project root and returns this JSON once in its final native message (duplicating full JSON verdicts via `send_message` is blocked by `REVIEW-4-SEND-MESSAGE-GATE`); `native-review-proof` is generated after completion and verifies the absence of `prompt_bias_issues` and `reviewer_isolation_issues`.  
`record-review --report <JSON|-> --native-evidence <proof>` matches the JSON against the native final message and writes an immutable record.  
For a routine `self_review`, specify `review_kind` explicitly with identical `parent` and `reviewer` IDs; self-review is not an independent audit.  
`needs_changes` and `open` findings persist and block completion; `review-disposition` records parent handling separately without overwriting the auditor's verdict.  
Any change to material conclusions, KB modules, evidence, or the response requires a new clearance; unchanged evidence collection need not be repeated.  
Detailed fields and commands are in [workflow.md](../skills/upwork-init/references/workflow.md#independent-review).  

`native-executor-metadata <project> --conversation <UUID> --role primary|AA|AF [--parent <UUID>] [--save]` reads actual metadata from the active platform, tracking `requested`/`observed` and verification status separately; `--save` writes an immutable snapshot.  
<!-- 2026-11-23 "Delegate subagent model selection to parent agents and remove hardcoded outdated models": https://github.com/dmitry-ai/harness/issues/133 -->  
Codex compares model and effort against the parent's native spawn call; Antigravity checks the parent's native `invoke_subagent` selection against available generation/executor/model configuration metadata.  
Role mappings and the parent-driven subagent selection policy live in `runtime.json`; metadata inspection never launches models and never backfills unknowns from `runtime.json`.  
A programmatic receipt does not guarantee substantive truth: A.A evaluates meaning.  

# Exact Journal and External Export

<!-- 2026-10-23 "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader": https://github.com/dmitry-ai/harness/issues/16 -->  
<!-- 2026-11-21 "Add idempotent Antigravity PreInvocation turn-begin hook and dry-run flag": https://github.com/dmitry-ai/harness/issues/116 -->  
`turn-begin <project> [--dry-run] --platform codex` establishes the native turn and applicability of FILE-3/EXEC-5/DOC-2 regardless of text format (`--dry-run` validates native ownership and hygiene checks without writing receipts or upgrading journals); Antigravity requires `--conversation <native-uuid> --platform antigravity` (and runs idempotent `turn-begin` automatically on the first `PreInvocation` of a primary turn in tracked workspaces via `check_pre_invocation.py`).  
<!-- 2026-11-21 "Add read-only answer-check pre-flight validation command to harness CLI": https://github.com/dmitry-ai/harness/issues/117 -->  
<!-- 2026-11-23 "Codify mandatory TDD workflow and ratchet contract in Harness documentation": https://github.com/dmitry-ai/harness/issues/139 -->  
<!-- 2026-11-23 "Codify mandatory pre-TDD Issue-First workflow in Harness rules and documentation": https://github.com/dmitry-ai/harness/issues/147 -->  
<!-- 2026-12-07 "Codify unified hierarchical heading numbering across Harness normative rules": https://github.com/dmitry-ai/harness/issues/587 -->  
`answer-check <project> --response-file <candidate-answer> [--conversation <native-uuid>]` runs all candidate-response gates (`LINK-4` / `LINK-5`, `DOC-4`, `heading_numbering`, `DOC-2`, `VERIFY-1` / `ResponseEvidenceAuditor` / `local_source_grounding_issues`, `compaction_check`, `EXEC-5` / `issue_first_check`, `EXEC-2` / `tdd_check`, and `EXEC-5` / `code_lifecycle_check`) in one read-only pass for primary turns, Plan Mode, and child `A.A` / `A.F` subagents without writing to `ꙮ` or `ꘖ/data/turns` (exit code `0` when valid, `2` when validation issues are found).  
<!-- 2026-11-23 "Document JSON metadata header contract in rules and references": https://github.com/dmitry-ai/harness/issues/152 -->  
`answer-prepare <project> --response-file <exact-final-answer>` records the exact native requests and response (automatically prepending a tab-indented JSON metadata header to new journal response files while returning `body_sha256` alongside on-disk `response_sha256` so clean chat replies pass `check_stop_gate.py` and `journal-sync`), verifies read-back bytes and prior clearances of linked documents/analysis, and returns `response_file` and `ready: true`.  
<!-- 2026-11-03 "Replace persistent journal daemon with foreground-only idempotent reconciliation": https://github.com/dmitry-ai/harness/issues/41 -->  
`journal-sync <project> --conversation <native-uuid>` synchronously reconciles a completed native reply against the journal; a skipped preparation is recovered post-hoc, and any byte discrepancy is saved as a conflict without overwriting history.  
<!-- 2026-12-30 "Document unified manual journal topology, coordinate grammar, and journal-read CLI": https://github.com/dmitry-ai/harness/issues/1422 -->  
`journal-resolve <spec>... [--project <root>] [--journal <dir>] [--map <PROJ>=<PATH>]... [--format json|text]` and `journal-read <spec>... [--project <root>] [--journal <dir>] [--map <PROJ>=<PATH>]... [--include-request] [--max-chars <N>] [--format text|json]` deterministically parse and read `JournalCoordinate` expressions (`[<PROJ>.]ꙮ[M][.<side>][.<N>[.<sec>]]`, including brace lists like `{ꙮM.217, ꙮ.634}` and `NGP.{ꙮ.1, ꙮM.49}`) across automated `ꙮ/{≻,≺}` and manual `🕮/ꙮM/{≻,≺}` journals with strict polarity (`≻`/legacy `req` = user request; `≺`/legacy `res` = agent response, default when omitted), binding external `<PROJ>` prefixes solely via explicit per-call `--map <PROJ>=<PATH>` (zero static project aliases in `paths.json`).  
<!-- 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792 -->  
`journal-backfill-artifacts <project> [--step <N> | --conversation <UUID> | --all] [--dry-run] [--platform antigravity|codex|opencode]` transactionally reconstructs historical user-facing turn artifacts from trace indices (falling back to live `brain/` files only when no later edits exist), rewrites the composite step file with `"Backfilled": true`, mints a bound `publication_admission` receipt (`"historical_artifact_backfill": true`), deletes superseded receipts, and updates `answer-groups` and `turns` state while preserving `prepared.body_sha256` (`--dry-run` previews headings, anchors, structural gates, and `ARCH-1` telemetry without mutating disk).  
<!-- 2026-11-22 "Auto-name Antigravity conversations from project journal step numbers": https://github.com/dmitry-ai/harness/issues/120 -->  
`sync-conversation-title <project> --conversation <native-uuid> [--journal <dir>] [--dry-run]` computes the sorted comma-separated project Journal `ꙮ` step numbers belonging to that conversation (e.g., `211` or `191, 204`) and updates the Antigravity conversation title via the active instance's local `LanguageServerService/UpdateConversationAnnotations` RPC (also executed automatically during Antigravity `turn-begin`, `answer-prepare`, and `journal-sync`).  
<!-- 2026-11-03 "Replace persistent journal daemon with foreground-only idempotent reconciliation": https://github.com/dmitry-ai/harness/issues/41 -->  
All journal execution is foreground-only: `turn-begin` reconciles earlier completed turns of its current conversation, and `answer-prepare` records the present response without registering or launching a persistent process.  
Native delivery is confirmed on the next foreground working call after publication; if no later call occurs, it remains unverified.  
<!-- 2026-11-20 "Remove retired journal-watch subsystem and prune delivered checkpoint recovery directories": https://github.com/dmitry-ai/harness/issues/105 -->  
<!-- 2026-11-21 "Offload bulky compaction arrays to recovery index and add recover-checkpoint dry-run mode": https://github.com/dmitry-ai/harness/issues/119 -->  
`--no-watch` and the Python `watch` parameter are compatibility inputs and never enable autonomous work; on compacted turns, `turn-begin`, `recover-checkpoint`, and `answer-prepare` offload full `pre_checkpoint_records` and read/evicted file lists to `ꘖ/data/turns/<turn_key>-recovery/index.json` (keeping `stdout` concise), `recover-checkpoint <project> [--conversation <native-uuid>] [--dry-run]` supports a read-only `--dry-run` `file_index` (`SHA-256`, byte/line counts, and citation re-read flags) for Plan Mode without bypassing `COMPACT-1`, and confirmed `delivered` turns prune temporary `<turn_key>-recovery/` checkpoint directories.  
Repeated unchanged reconciliation preserves domain-state bytes, timestamps and mtime; real changes and conflicts are recorded without silently replacing history.  
New answers pass the current applicable document, source, and approval gates and retain an immutable admission proof; repeated historical verification checks the selected recorded sources and approvals without reapplying wall-clock freshness rules.  
Missing legacy admission proofs remain visible gaps, and prior failed admission is not bypassed by recovery.  
Exact guarantees and limits are in the [turn completion contract](../references/turn-completion.md#limits-and-verification); saved state does not prove rule comprehension, and preparation does not prove UI delivery.  

`validate_step.py --dir <journal> --all` validates pairs and checks for stale reservations.  
<!-- 2026-11-02 "Prevent journal-watch duplicate pairs on orphan steps, block direct journal writes bypassing answer-prepare, add recover-turn-violation, and harden watcher lifecycle": https://github.com/dmitry-ai/harness/issues/36 -->  
`recover-turn-violation <project> --conversation <native-uuid> [--reason <note>]` records a retrospective violation receipt in `ꘖ/data/turns/<turn_key>-violation-recovery.json` so `answer-prepare` can complete the journal with `answer-groups` receipts after an earlier `EXEC-5` or `http_fetch` tool-call violation in the same turn; direct writes to `ꙮ/**/req|res/*.md` and standalone `record_step.py` invocations are blocked by the PreToolUse gate.  
<!-- 2026-11-22 "Enforce similar-project parity in turn lifecycle gates and Antigravity hooks": https://github.com/dmitry-ai/harness/issues/123 -->  
`similar-project-exempt <project> --peer <repo-or-root> --reason "<reason >= 30 chars>" [--conversation <native-uuid>]` records an audited technical exemption in `ꘖ/data/turns/<turn_key>-similar-exemptions.json` when changes in a declared `similar_projects` peer or `affiliated_paths` source do not apply to that sibling project.  
<!-- 2026-11-23 "Codify mandatory TDD workflow and ratchet contract in Harness documentation": https://github.com/dmitry-ai/harness/issues/139 -->  
`ratchet-ok <project> --file <test-file> --reason "<reason >= 30 chars>" [--conversation <native-uuid>]` records an audited `RATCHET-OK` approval in `ꘖ/data/turns/<turn_key>-ratchet-ok.json` when a user decision or changed requirement genuinely requires modifying or removing an existing test expectation (test-fitting excuses are rejected; `RATCHET-OK:` lines in linked GitHub issue Evidence JSON are also honored).  
`tdd-check <project> [--conversation <native-uuid>]` runs read-only diagnostics of the active turn's `EXEC-2` Red-First TDD and Full-Suite-Green state (exit code `0` when valid, `2` when violations exist), complementing the live `PreToolUse` TDD/ratchet/behavioral gate in `check_rules_and_server_gate.py`, the Git `pre-commit` TDD/ratchet gate in `agent_tools/git_gate.py`, and the `Stop` gate in `check_stop_gate.py`.  
<!-- 2026-11-23 "Codify mandatory pre-TDD Issue-First workflow in Harness rules and documentation": https://github.com/dmitry-ai/harness/issues/147 -->  
`issue-first-check <project> [--conversation <native-uuid>]` runs read-only diagnostics of the active turn's `EXEC-5` pre-TDD `Issue-First` state (verifying that an open parent/strategic GitHub issue was created or fetched strictly before any test, production code, or versioned deliverable write in a GitHub-backed repository; exit code `0` when valid, `2` when violations exist), complementing live `EXEC-5-ISSUE-FIRST-GATE` (`PreToolUse`, running strictly before `EXEC-2-TDD-GATE`), `df_github_issue.py` `pre_flight_issue_first`, Git `pre-commit`, and `check_stop_gate.py`.  
Service records in `ꘖ/data/.journal` are bound to the journal path, token, and SHA-256 digests; file publication is atomic.  
<!-- 2026-11-02 "Prevent journal-watch duplicate pairs on orphan steps, block direct journal writes bypassing answer-prepare, add recover-turn-violation, and harden watcher lifecycle": https://github.com/dmitry-ai/harness/issues/36 -->  
Legacy `record-answer <project> --response-file <exact-final-answer>` and `agent_tools.journal` (`record_step` / `recover_step`) remain as internal compatibility and recovery primitives; standard primary turn completion uses `answer-prepare`.  
Reserving the entire request group upfront prevents sequence gaps after crashes.  
<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
<!-- 2026-11-20 "Remove automatic Context.md generation from project initialization and finalize stage": https://github.com/dmitry-ai/harness/issues/104 -->  
`stage ... finalize` verifies the current KB, reviews, journal, emptiness of `ꘖ/data/scratch`, and absence of one-off scripts in the project without automatically building `Context.md`; this certifies response readiness rather than confirmed UI delivery.  

<!-- 2026-11-03 "Refactor generate_context.py to export only current timestamp and Agent KB excluding Evidence": https://github.com/dmitry-ai/harness/issues/42 -->  
<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
`generate_context.py [<project> | --root <project>] [--config <context.json>] [--output <path>] [--dry-run]` exports the current generation timestamp and the Agent Knowledge Base (`ꘖ/KB`: all `.md` files, strictly excluding the `Evidence` subfolder) to `Ⰿ/≻/♙/Context/output/Context.md` (legacy `ꙮ/0/Context.md`).  
If `--config` is omitted, it defaults to `default_context_config()`; custom manifests remain supported via `--config`.  
All paths are confined to the project root; an export never overwrites a source file.  
`Context.md` is built for manual submission to an external agent, primarily Gemini DeepThink; internal agents never use it as their working KB.  

<!-- 2026-10-11 "Extract self-contained .agents toolkit, deterministic validation CLI, and rule architecture from wayse.pt": https://github.com/dmitry-ai/harness/issues/2 -->  
# Additional Tools

`snapshot_draft.py <draft.md> --turn <ID>` saves exact bytes to a sibling `draft.prev.md` and the `ꘖ/data/.draft-snapshots` archive; repeating within the same turn preserves the initial baseline.  
`validate_links.py <files> --local-anchors` validates local file targets, heading anchors, and JSON pointers; `--unique-urls` enforces an explicit no-duplicate-URL policy.  
<!-- 2026-10-17 "Prohibit URL percent-encoding in authored Markdown links (LINK-5) and add --readable link validator": https://github.com/dmitry-ai/harness/issues/9 -->  
`validate_links.py --readable <files>` checks LINK-5 in authored Markdown/text/HTML source: authored links must preserve spaces and Unicode, whereas URI encoding performed by a downstream renderer is not flagged.  
Build new links with `agent_tools.links.markdown_link`; `readable_reference` strips unnecessary percent-encoding from paths and fragments while preserving significant query parameters and delimiters.  
`check-project`, `record-answer`, `finalize`, and shared publication helpers validate authored text while preserving verbatim quotes, code blocks, primary captures, and the exact journal.  
`validate_anchors.py <files> --include-code` checks raw HTML anchors over HTTP; it does not prove DOM state, authentication, or semantic applicability.  
Exit codes for standalone link tools: `0` — checks passed; `1` — input or local validation error; `2` — network check unconfirmed.  
`safe_commit.py --repo <root> --file <path> -m <message> [--execute]` verifies the exact Git index, unstaged/conflicted files, and Markdown links without running `git add` or `git push`.  
<!-- 2026-10-24 "Enforce Git --no-optional-locks read gate, add git_shim.py wrapper, and add PreToolUse rules budget and server hygiene gates": https://github.com/dmitry-ai/harness/issues/17 -->  
<!-- 2026-10-31 "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare": https://github.com/dmitry-ai/harness/issues/27 -->  
<!-- 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620 -->  
`harness.py git-read [root] [status|diff|log|rev-parse|show|ls-files] [--short] [--stat] [--check] [--arg <arg>]` (or `upwork_project.py git-read`) executes read-only Git commands strictly with `--no-optional-locks` and `GIT_OPTIONAL_LOCKS=0`; the native `git_shim.py` launcher (`shim/git.exe`, compiled from `shim/git_shim_launcher.cs`) intercepts read-only `git` invocations in `PATH` across Cygwin (`bash.exe`) primary shells, `pwsh.exe` rare fallback shells, and direct subprocesses without invoking `cmd.exe`, injecting `--no-optional-locks` and forwarding exact `argv` bytes.  
<!-- 2027-01-01 "Document git-blame-scope line-level attribution in rules and CLI docs": https://github.com/dmitry-ai/harness/issues/1652 -->  
`harness.py git-blame-scope <repo> --baseline <ref> [--until <ref>] [--format json|text]` (`Df.Core.Git.GitLineAttribution`) intersects `git diff -U0 <baseline>..<until>` hunks with `git blame --line-porcelain` using `--no-optional-locks` read-only Git commands and reports per-file changed hunks, line numbers, and untouched legacy line counts so agent-code audits never pull untouched legacy author code into scope.  
<!-- 2026-11-26 "Codify daily Git tagging and tagged GitHub links in rules and documentation": https://github.com/dmitry-ai/harness/issues/265 -->  
<!-- 2027-01-01 "Document worktree-land --batch and bidirectional --related in README-agent-tools": https://github.com/dmitry-ai/harness/issues/1599 -->  
`harness.py repo-tag <repo> [--commit <ref>] [--date YYYY-MM-DD] [--file <path>] [--lines L1-L10] [--anchor <id>] [--push]` assigns an idempotent daily-counter lightweight Git tag (`YYYY-MM-DD` for the first tag of a calendar day, `YYYY-MM-DD--<N>` for `N >= 2` in `runtime.json → timezone`), optionally pushes the tag, and emits a verified tagged GitHub URL (`LINK-6`); `worktree-land <worktree> [--batch <wt2> ...] [--push] [--tag] [--remove]` lands one or more linked worktrees atomically via `BatchWorktreeLander` (running a fast `< 0.3 s` turn-hygiene preflight and isolated `PerTestDurationGate` reconfirmation for `<= 5` `untouched_breaches` when `touched_breaches` is empty, and tagging landed commits automatically with `--tag`), and `harness.py repo-tag-retro <repo> [--include-task-groups] [--extra-commit <ref>] [--apply] [--push]` plans or retroactively applies daily tags to historical closing and referenced commits.  
<!-- 2026-11-24 "Add deterministic reactive wait primitive for transient repository and journal contention": https://github.com/dmitry-ai/harness/issues/199 -->  
`harness.py wait-repo <repo> [--clean | --lease-free] [--timeout <S>] [--poll <S>]` waits reactively in the foreground until a repository's FIFO landing lease is free (with PID liveness pruning) and/or `git --no-optional-locks status --porcelain` is empty, complementing `answer-prepare --wait-timeout <S>` (which retries transient lock/lease contention while failing fast with `"retryable": false` on permanent defects).  
<!-- 2026-10-30 "Implement /df-github-issue skill and df_github_issue.py CLI with UTF-8 file input and mandatory API read-back verification": https://github.com/dmitry-ai/harness/issues/20 -->  
<!-- 2026-11-22 "Add audited transfer-repo subcommand to df_github_issue.py": https://github.com/dmitry-ai/harness/issues/126 -->  
<!-- 2026-11-23 "Codify mandatory pre-TDD Issue-First workflow in Harness rules and documentation": https://github.com/dmitry-ai/harness/issues/147 -->  
<!-- 2026-11-23 "Document JSON metadata header contract in rules and references": https://github.com/dmitry-ai/harness/issues/152 -->  
<!-- 2027-01-01 "Document worktree-land --batch and bidirectional --related in README-agent-tools": https://github.com/dmitry-ai/harness/issues/1599 -->  
`df_github_issue.py [lint|fetch|create|edit|comment|close|audit-repo|transfer-repo] ...` performs deterministic fetching (`fetch` with read-back Evidence persistence for already-open parent issues), creation (enforcing `pre_flight_issue_first` dirty-repo rejection for unparented issues, `open`-parent verification for `--parent <N>`, and automatic tab-indented JSON metadata header prepending unless `--no-metadata` is specified), editing, commenting, closing, single-call bidirectional cross-repo `--related <url[,url...]>` linking (updating reciprocal `Related:` blocks and persisting read-back Evidence JSON on both sides via `CrossRepoLinkSynchronizer`), and auditing of GitHub issues from UTF-8 files without BOM (`--body-file`) via `gh api --input -` with pre-flight syntax linting and mandatory byte-exact read-back verification per the [df-github-issue](../skills/df-github-issue/SKILL.md) skill, as well as audited repository ownership transfers (`transfer-repo --repo <owner/repo> --new-owner <org>`) with read-back verification and Evidence persistence.  
`validate_statements.py <directory>` checks non-empty `.md` and `Test.md` files in numbered statement directories; it does not prove substantive truth.  
<!-- 2026-11-24 "Create /df-analysis skill and codify mandatory analytical rules": https://github.com/dmitry-ai/harness/issues/182 -->  
<!-- 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618 -->  
`problem-metadata <project> [--issue <URL>... | --no-issue] [--source-project <path>] [--mode triage_only|design_draft] [--format json|markdown]` builds the tab-indented JSON metadata block for `# 0` of a [df-analysis](../skills/df-analysis/SKILL.md) complex problem analysis with a mandatory string `Issue` key mirroring Journal and GitHub issue metadata (repeatable `--issue` records second and subsequent unique verified URLs in `"Additional Issues"` while keeping `"Issue"` a string or `null`, and supports `--mode design_draft` on verified zero-code-write analytical turns and `--mode triage_only` on fatigued turns).  
<!-- 2026-11-24 "Create /df-analysis skill and codify mandatory analytical rules": https://github.com/dmitry-ai/harness/issues/182 -->  
<!-- 2026-11-24 "Add FILE-6 warning banner rule for out-of-workspace file-scattering recommendations": https://github.com/dmitry-ai/harness/issues/200 -->  
<!-- 2026-11-25 "Require separate companion /df-analysis tracks for every complex problem analysis": https://github.com/dmitry-ai/harness/issues/249 -->  
<!-- 2026-12-07 "Codify unified hierarchical heading numbering across Harness normative rules": https://github.com/dmitry-ai/harness/issues/587 -->  
`analysis-check <project> --response-file <candidate.md> [--mode auto|general|problem]` validates candidate Markdown against unified continuous hierarchical heading numbering (`heading_numbering`), the `DOC-4` Markdown table ban, `DOC-2`/`DOC-3` epistemic and Pareto candidate admissibility plus hypothesis-to-method and hypothesis-to-issue traceability (`HypothesisCoverageSpecification`), `DOC-5` four-track separate hierarchical complex problem analysis contract (Primary Problem plus separate Culprit/Provenance, Test & Verification Escape, and Journal & Reporting Integrity analyses, validated per block), and the mandatory `FILE-6` warning banner on out-of-workspace file-scattering recommendations, returning structured `analysis_quality` telemetry in JSON output (exit code `0` when valid, `2` when violations exist).  
<!-- 2026-11-26 "Add deterministic rules-audit CLI and aggregate budget enforcement": https://github.com/dmitry-ai/harness/issues/244 -->  
`rules-audit [--primary <dir>] [--workspace <dir>] [--semantic-brief] [--format json|text]` runs deterministic offline detection of configuration smells across shared `rules/*.md`, skills, and auto-loaded workspace `AGENTS.md`/`GEMINI.md` (per-file `<= 6,000` B and aggregate `always_on` `<= 24,000` B / `<= 7,000` tokens budgets, HTML comments, cross-platform Codex directives, broken links and blind references, instruction drift, and `always_on`-vs-skill duplication; exit `0` when clean, `2` on violations) and optionally renders a neutral read-only `A.A` semantic audit brief (`--semantic-brief`).  
<!-- 2026-11-26 "Enforce cross-reference compliance in PreToolUse and Git gates": https://github.com/dmitry-ai/harness/issues/306 -->  
`xref-check <repo> [--lang all|python|js|java] [--file <rel> ...] [--format text|json]` and `xref-sync <repo> [--lang all|python|js|java] [--dry-run] [--file <rel> ...] [--format text|json]` verify and synchronize navigable `@used-by` / `@uses` / `@see` / `@override` annotations across Python, JavaScript/TypeScript, and Java code (`CODE-3`), complemented by live `XREF-GATE` enforcement in `PreToolUse` (priority `127`), Git `pre-commit` (`staged_gates.py`), and `worktree-land` (`xref_integrity`).  
<!-- 2026-12-31 "Add unicode-literal-fix CLI via LiteralUnicodeFixer": https://github.com/dmitry-ai/harness/issues/1506 -->  
<!-- 2026-12-31 "Document code1.literal_unicode gate and unicode-literal-fix CLI": https://github.com/dmitry-ai/harness/issues/1515 -->  
`unicode-literal-fix <repo> [--check|--apply] [--file <rel> ...] [--format json|text]` audits (`--check`) or atomically rewrites (`--apply`) printable non-ASCII Unicode escape sequences (`\uXXXX`, `\UXXXXXXXX`, `\u{XXXX}`, PowerShell `` `u{XXXX} ``) to literal UTF-8 across Python, JavaScript/TypeScript, PHP, Java, Kotlin, C/C++, and PowerShell files (`CODE-1` `code1.literal_unicode`, enforced in `PreToolUse` and Git `pre-commit` while preserving control/invisible/combining escapes and upstream Magento core paths).  
<!-- 2026-11-26 "Add blocking architecture audit gates with module-hash caching": https://github.com/dmitry-ai/harness/issues/363 -->  
<!-- 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618 -->  
<!-- 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630 -->  
<!-- 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724 -->  
<!-- 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726 -->  
<!-- 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819 -->  
<!-- 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826 -->  
`arch-prepare <project> --parent <uuid> --kind code_diff|design|response [--spec-file <md>] [--response-file <md>] [--repo <repo>] [--file <rel> ...] [--issue <url>] [--remediation-log <json>] [--remediation <ID=summary>] [--consume-input]`, `arch-dispatch <project> --package <ref> --parent <uuid> [--reviewer <uuid>] [--repo <repo>]`, `arch-review-input <project> --package <rel> [--parent <uuid>] [--reviewer <uuid>]`, `arch-record-review <project> --report <json> --parent <uuid> --reviewer <uuid> [--native-evidence <json>] [--wait-timeout <S>] [--consume-input]`, `arch-abort-dispatch <project> --package <ref> --parent <uuid> --reviewer <uuid> --reason <text> [--native-evidence <json>] [--wait-timeout <S>]`, `arch-prepare-pivot <project> --parent <uuid> [--issue <url>] [--kind code_diff|design] [--repo <repo>] [--turn-request <text>]`, `arch-pivot-input <project> --package <rel> [--parent <uuid>] [--reviewer <uuid>] [--repo <repo>]`, `arch-record-pivot <project> --report <json> --parent <uuid> --reviewer <uuid> [--repo <repo>] [--native-evidence <json>] [--wait-timeout <S>] [--pivot-reset-step <N>] [--consume-input]`, `arch-pivot-builder-prompt <project> --pivot <pivot_id> [--repo <repo>]`, `arch-verify-factual-claim <repo> --file <rel> --claim symbol_exists|import_exists|sloc_budget [--symbol <name>] [--limit <N>]`, `arch-record-adr-precedent <project> --artifact-key <key> --target <rel> [--symbol <name>] --violation-class missing_pattern|overengineering|strawman_alternative|suboptimal_paradigm --decision <text> [--issue <url>] [--conversation <uuid>] [--backend <dir>]`, and `arch-check <project> [--repo <repo>] [--response-file <md>] [--issue <url>] [--parent <uuid>] [--format json|text]` govern software design pattern specifications (`ARCH-1`) and independent read-only `arch-auditor` falsifier audits (`ARCH-2`) under `ꘖ/data/arch-reviews/`: read-only zero-production-code-write responses run deterministic Tier-0 checks only (`ReadOnlyTurnSpecification`, `0` LLM audits, `design_draft` parent issue locks); bounded worktree edits (`<= 8` production files under `WorktreeAuditPolicy`) run a single unified `code_diff`+`design` pass (`unified_design: true`, Tier-0 `ast_manifest` / acyclic `code_size_ops` & `hook_budget_ops`); `ReviewLedgerWriter` tracks `MAX_ROUNDS = 2` telemetry without round-cap lockouts, enforces `CANONICAL_RULE_IDS`, Round-2 `DELTA_CHECKLIST` / `DELTA_VERIFY` `ImpactManifest` scoping with non-blocking `advisory_backlog`, optional post-Round-2 `accepted_adr_precedents`, and `DispatchAborter` trace-defect aborts across `ARCH-AUDIT-GATE` (`PreToolUse`, priority `105`), `EPISTEMIC-CONVERGENCE-GATE` (`135`), Git `pre-commit` (`staged_gates.py`), `ANSWER_GATES`, and `STOP_GATES`.  
<!-- 2026-11-24 "Add /df--harness--improvement--performance skill and update platform adapters": https://github.com/dmitry-ai/harness/issues/193 -->  
`perf-timesheet [--trace <jsonl> | --conversation <uuid> | --project <root> --journal-step <N>] [--instance <id>] [--summary-db <db>] [--turn-start-step <S>] [--turn-end-step <E>] [--top-gaps <N>] [--output <json>] [--format json|text]` extracts deterministic Antigravity/Codex turn chronometry, model switches, prompt-cache misses, `CHECKPOINT` compaction pauses, truncated outputs, categorized command durations, background test idle waits, and top wall-clock gaps for [/df--harness--improvement--performance](../skills/df--harness--improvement--performance/SKILL.md).  
`perf-profile-tests [<tests-dir>] [--workers <N>] [--module <name>] [--pattern <glob>] [--module-timeout <S>] [--cprofile] [--top <N>] [--cprofile-top <N>] [--output <json>] [--format json|text]` profiles `unittest` modules in parallel inside isolated workers, aggregating per-file/per-test timings, `subprocess.Popen` (`git`/`python`/`other`) and `time.sleep` overhead, and optional `cProfile` hotspots for [/df--harness--improvement--performance](../skills/df--harness--improvement--performance/SKILL.md).  
<!-- 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781 -->  
`magento-deploy <project> --env local|remote [--mode auto|static|full|upgrade] [--module <pkg[:ver]> ...] [--composer-mode auto|none|reinstall|update|install] [--verify] [--hold-lease] [--dry-run] [--format json|text]`, `magento-verify-local <project> [--url <URL> ...] [--asset-url <URL> ...] [--release-lease]`, and `magento-deploy-lease <project> status|acquire|release [--env local|remote|all]` serialize local and remote Magento builds/module upgrades under separate FIFO `LandingLease` queues (`ꘖ/data/magento-deploy/leases/{local,remote}`), enforce read-only turn rejection (`ReadOnlyTurnSpecification`) and commit-bound localhost verification receipts before production deploys, and invoke Cygwin `ssh.exe`, `php.exe`, and `composer` PHAR directly via `subprocess.run` `argv` lists without `PowerShell 5.1`.  
<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
`idea-detect <project> [--profile <id>] [--format json|text]`, `idea-audit <project> [--profile <id>] [--jvm-check] [--strict-names] [--format json|text]`, and `idea-apply <project> [--instances 12] [--title-prefix <PREFIX> | --auto-title-prefix] [--rename-only] [--name-prefix <slug>] [--profile <id>] [--icon <path>] [--dry-run] [--jvm-check] [--format json|text]` detect, audit, generate, and standardize `Ꙩ` (`V2`) multi-instance IntelliJ IDEA workspaces (`31` canonical `<excludePattern>` entries, `<No SDK>` `misc.xml`, `.idea/.name` slot titles, commercial Magento 2 `df.tips/t/2412` and Xdebug/vhost invariants, live JVM `jps-model.jar` + `df-idea.jar` macro verification, and extensible `BaseProfile` plugins) for [/df--Ꙩ](../skills/df--Ꙩ/SKILL.md).  
`metrics <trace.jsonl> ... [--bindings <JSON>] [--project <project>]` aggregates fresh input, cache read, output tokens, and tool calls from observed trace data, deduplicating repeated exports and keeping unknown fields unknown rather than zero.  

<!-- 2026-10-20 "Implement /df-article and /df-proposal client-text skills, AI-slop linter, scoped baseline diffs, and semantic § rendering": https://github.com/dmitry-ai/harness/issues/13 -->  
# Client Text

Article profile: [df-article](../skills/df-article/SKILL.md); Upwork proposal profile: [df-proposal](../skills/df-proposal/SKILL.md).  
Both profiles share the same [workflow](../references/client-text/workflow.md), [review contract](../references/client-text/review.md), CLI, and library.  
[Commands and schemas](../references/client-text/operations.md) cover `begin`/`check`/`apply`, the block map, `sources`/replay, native review provenance, and journaling.  
`df_article.py` and `df_proposal.py` select the format preset; `df_text.py` runs the shared operations without duplicating implementation code.  
<!-- 2026-10-23 "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader": https://github.com/dmitry-ai/harness/issues/16 -->  
`source-check` binds the exact URL, anchor, and quote from saved HTTP/DOM bytes to the candidate; `manifest.source_checks` is mandatory for all external URLs in the candidate, including mechanical edits.  
`lint --network --project <root>` also records failed probes.  
Clearance checks and reviewer `source_reviews` enforce the [unified source contract](../references/client-text/sources.md#mandatory-source-clearance).  
Substantive readiness requires primary evidence and independent clearance; a passing linter validates only its structural rules.  

# Regression Suite

<!-- 2026-11-23 "Codify fail-fast defaults and prohibit schedule timers over run_command in rules and docs": https://github.com/dmitry-ai/harness/issues/164 -->  
<!-- 2026-11-24 "Enable parallel pytest-xdist full-suite execution and outcome parsing": https://github.com/dmitry-ai/harness/issues/178 -->  
<!-- 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796 -->  
Canonical parallel fail-fast runners: `python -m pytest <.agents>/tests -n auto --dist worksteal -x` (executes existing `unittest.TestCase` modules across CPU cores with worksteal load balancing, automatic `tests/conftest.py` path and `HARNESS_TEST_NO_FSYNC=1` setup, and fail-fast exit) and `python <.agents>/scripts/harness.py run-tests <.agents>/tests [--workers N] [--module-timeout 300] [--no-failfast] [--module <name>] [--force-full-suite] [--format text|json]` (defaults to `pytest --dist worksteal`, schedules modules using persisted timings, enforces watchdog timeouts, and cancels sibling workers immediately on first failure); inside a linked worktree, manual unfiltered full-suite runs are blocked by both `run-tests` and `FailfastGate` unless `--force-full-suite` or `HARNESS_LAND_VERIFIER=1` is set—run targeted module tests during Red/Green and delegate the single full-suite pass to `worktree-land` (without `--no-tests` on executable diffs).  
<!-- 2026-11-24 "Document narrow inner TDD loop and single parallel full-suite pass": https://github.com/dmitry-ai/harness/issues/183 -->  
Inner TDD loop discipline (`EXEC-2`): on intermediate Red/Green debugging iterations inside a linked worktree, run a narrow single-file or `-k` filter (`python -m pytest <file> -k <test_name> -x`, where a `-k` typo exits immediately with code `5` `no tests ran` instead of `unittest`'s silent `Ran 0 tests` / `OK`) rather than re-running unrelated slow files, and delegate the full test suite to `worktree-land` (or run it once on `main` for non-worktree repositories).  
<!-- 2026-11-23 "Codify fail-fast defaults and prohibit schedule timers over run_command in rules and docs": https://github.com/dmitry-ai/harness/issues/164 -->  
<!-- 2026-11-25 "Refactor shared rules into compact three-layer M-2 architecture": https://github.com/dmitry-ai/harness/issues/242 -->  
Direct `unittest` fallback must also enable fail-fast and a synchronous startup window (`WaitMsBeforeAsync: 10000`, enforced by `EXEC-2-TEST-FAILFAST-GATE` in `PreToolUse`, alongside `EXEC-4-SCHEDULE-GATE` blocking redundant `schedule` timers over active `run_command` or `invoke_subagent` tasks): `python -m unittest discover -f -s <.agents>/tests -p test_*.py -v`.  
<!-- 2026-11-23 "Replace monolithic CLI router with declarative registry and modular docs": https://github.com/dmitry-ai/harness/issues/168 -->  
Subsystem references: [Worktrees, FIFO Landing Lease, and Parallel Testing](docs/worktrees-and-testing.md) and [Open-Closed Plugin Registries and Code Size Ratchet](docs/plugin-registries.md) (or run `harness.py cli-docs` for the generated command index).  
<!-- 2026-11-25 "Add workspace-local shadow-replay CLI command and EXEC-2 acceptance gate": https://github.com/dmitry-ai/harness/issues/237 -->  
`harness.py shadow-replay <project> --conversation <UUID> [--launcher <launcher>] [--workspace <root>] [--platform antigravity|codex] [--backend <dir>] [--response-file <md>] [--keep]` replays remaining downstream `/upwork-init` CLI and hook stages (`PreInvocation`, `turn-begin`, review authorization, `answer-check`, `answer-prepare`, `stage finalize`, and `Stop Gate`) on an isolated workspace-local copy under `<workspace>/ꘖ/data/scratch/shadow-replay/` (preserving live source files and suppressing live Antigravity title RPCs), cleans up the shadow copy automatically on exit, and reports `stages_verified` alongside `stages_not_run` (exit code `0` when valid, `2` on failure).  
`UPWORK_CAPTURE_DIR` points tests to saved `*/source.json` fixtures; the test suite creates temporary directories and never modifies real projects or browser state.  
During cleanup, delete only temporary files created by your own run; preserve material evidence and active reservations.  

<!-- 2026-10-17 "Enforce complete client attachment ingestion, verbatim media transcription, and intake-drain staging": https://github.com/dmitry-ai/harness/issues/7 -->  
# Material Lifecycle

`incoming` is used solely for pre-import staging.  
`intake-drain` verifies `snapshot`/`job_id`, copies unique bytes into project `Evidence`, and writes a source-path → SHA-256/permanent-path manifest; `--apply` deletes only verified unchanged staging files.  
Incomplete or unrecognized captures are preserved.  

<!-- 2026-10-19 "Prevent reviewer prompt poisoning, enforce read-only reviewer isolation, verify numerical claims, and require multi-template SEO/DNS checks": https://github.com/dmitry-ai/harness/issues/12 -->  
`save-analysis --candidate -`, `question-add --spec -`, `collect --plan -`, and `record-answer --response-file -` accept UTF-8 via stdin.  
A file input inside `<project>/ꘖ/data/scratch` passed with `--consume-input` is deleted after a confirmed write when its bytes are unchanged; by `finalize`, `<project>/ꘖ/data/scratch` must be empty.  
Without `--output`, `collect` still persists the captured response.  
The collector plan is stored in full inside publication provenance.  
Do not create one-off scripts inside projects (`check-project` rejects executable scripts in `ꘖ/data` and `.agents`).  

Canonical analysis publication updates the explicit `websites` block in the root project card: URL or `null`, role (`client|target`), and `basis_id` of the `identity` claim.  
The managed block protects surrounding manual text.  
<!-- 2026-11-21 "Initialize new Upwork projects in the V2 filesystem layout": https://github.com/dmitry-ai/harness/issues/110 -->  
User `🕮/` (legacy `KB/`) files are not modified.  
`Progress.md` is updated in place without archiving old navigation snapshots.  
Collector metrics maintain cumulative counters and the last 32 diagnostic events; legacy list formats migrate without losing known totals.  
