<!-- 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693 -->  
# OpenCode Adapter

These instructions apply in OpenCode Desktop (`A0.O` and `A6.O`) within Harness-managed workspaces.  
The unified configuration for environments, roles, and subagent selection is `AI/harness/Ⰿ/≻/♕/⛯/runtime.json`, and platform path layouts live in `AI/harness/Ⰿ/≻/♕/⛯/paths.json`.  
The shared tool is `AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py`.  
Pass `--platform opencode` to every internal command; declared OpenCode instances (`A0.O`, `A6.O`) and their `enabled` flags and `system_paths` are derived from `platforms.opencode` in `runtime.json` and `opencode-addons/Multi-Account/profiles.json`.  
Active session identity is provided by `OPENCODE_SESSION_ID` (`ses_*`, preserving exact case), and the active profile is determined from `OPENCODE_INSTANCE`, `OPENCODE_ACCOUNT`, `OPENCODE_DESKTOP_TEST_ROOT`, or `--instance`.  
`doctor --platform opencode` reports role configuration, subagent selection policy, configured environments/instances, and validates read-only V2 permissions in `platforms/opencode/agents/arch-auditor.md`; do not substitute its output for actual session metadata.  

`build-native` generates shared OpenCode V2 Markdown subagent definitions (`platforms/opencode/agents/{arch-auditor,af-worker,upwork-aa}.md`) from `runtime.json` without deprecated V1 frontmatter fields (`tools`, `permission`, `maxSteps`) and without hardcoding model IDs.  
`install-global` deploys `harness_hook_runner.py` and the owned `agents/*.md` definitions into each enabled OpenCode instance's `config_dir` (`~/.config/opencode` for `A0.O` and `%APPDATA%/OpenCode-A6/config/opencode` for `A6.O`), preserving user-owned `opencode.jsonc`, `service.json`, `plugins/`, and `skills/`.  
The `harness-lifecycle` and `harness-shell-env` OpenCode plugins live in `dmitry-ai/opencode-addons` and are installed strictly from canonical `C:/work/research/provision/code/AI/products/OpenCode/Addons/Ⰿ/≻/♕/⛯/Multi-Account/install.ps1` (never from a temporary worktree).  
Once `harness_hook_runner.py` is installed, `harness-lifecycle` automatically invokes `check_pre_invocation.py`, `check_rules_and_server_gate.py`, and `check_stop_gate.py` with `platform="opencode"`, `sessionId`, and `dbPath`.  

For `A.A`, `A.F`, and `ARCH` subagents, use the native `subagent` tool with the configured agent name (`upwork-aa`, `af-worker`, `arch-auditor`); inherit the parent session's model and variant unless an explicit task-appropriate override is justified.  
In `arch-auditor`, load the frozen package via `harness.py arch-review-input <project> --package <package> --reviewer "$env:OPENCODE_SESSION_ID"`, inspect files strictly read-only, and return one compact bare JSON verdict directly in the final response.  
<!-- 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699 -->  
<!-- 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850 -->  
The OpenCode adapter reads `opencode.db` strictly in SQLite read-only URI mode (`?mode=ro`) and synchronizes conversation titles exclusively through the loopback OpenCode service HTTP API (`PATCH /api/session/{id}`).  
Harness Control Plane hooks (`turn-begin` / `dfh_begin`) may invoke the active profile's local loopback stateless text endpoint (`POST /api/experimental/generate/text` with Basic Auth from `service.json`) without creating UI sessions, invoking tools, or mutating `opencode.db`.  
<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
`/df--Ꙩ` executes `skills/df--Ꙩ/SKILL.md` for `Ꙩ` (`V2`) project migrations, multi-instance IntelliJ IDEA workspace automation (`idea-detect`, `idea-audit`, `idea-apply`), commercial Magento 2 standards, and `BaseProfile` extensions.  
Before publishing the final response, write exact UTF-8-no-BOM text to `<root>/ꘖ/data/scratch/answer-<turn_key>.md` and run `harness.py answer-prepare <root> --response-file "<root>/ꘖ/data/scratch/answer-<turn_key>.md" --consume-input --conversation "$env:OPENCODE_SESSION_ID" --platform opencode` per the [unified contract](../references/turn-completion.md#answer-preparation).  
