---
name: df--freestyle
description: "Activates, operates, and deactivates user-controlled Analytical Freestyle Mode (𝗙) with zero-friction unrestricted CLI execution, batched Python inspection, clean chat replies, and automatic StopGate journaling; use for /df--freestyle and /df--strict."
---
<!-- 2026-12-30 "Synchronize normative rules, skills, and protocols for freestyle mode, isolated ORACLE/AA, and AF retirement": https://github.com/dmitry-ai/harness/issues/1355 -->  
# Analytical Freestyle Mode (`𝗙`)

Analytical Freestyle Mode (`𝗙`) provides a single, user-controlled analytical workspace mode across Antigravity, OpenCode (`mode: subagent` only, zero `mode: primary` profiles), and Codex without coding-gate friction.  

## 1. Activation, Persistence, and Deactivation

1. **User-only activation (`0 ms`):** include `/df--freestyle` (or `$df--freestyle`) in a user prompt to activate `𝗙` deterministically in `PreInvocation` without invoking `PolicyCompilerService`; once enabled, `𝗙` persists across subsequent turns of the same conversation with zero compiler overhead until explicitly exited.  
1. **Strict prohibition on agent self-activation:** agents are unconditionally forbidden from invoking `harness.py freestyle-enable` or mutating `FreestyleOverrideStore` (`FREESTYLE-AGENT-ENABLE-GATE`); only the user may activate `𝗙`.  
1. **Precedence:** Emergency Mode (`𝗘`, [df--emergency](../df--emergency/SKILL.md)) always takes priority over `𝗙`; when `𝗘` is inactive, `𝗙` supersedes strict code, review, and answer-hygiene gates.  
1. **Clean exit and watermark:** send `/df--strict` (or run `harness.py freestyle-disable <project> --conversation <uuid>`) to return to strict mode; `revoked_step` watermarks all earlier `𝗙` steps so subsequent strict turns are never penalized for freestyle reads or formatting.  

## 2. Operating Protocol Inside `𝗙`

<!-- 2027-01-01 "Synchronize normative rules and skills for 4-tier CLI architecture": https://github.com/dmitry-ai/harness/issues/1601 -->  
1. **`O(1)` `< 5` ms unrestricted CLI bypass and safety preservation:** `FreestyleReadOnlyGuard`, `GateEnforcementPolicy`, Watchdog (`_watchdog_tool_decision`), `TurnAspectPolicy.is_unrestricted_cli()`, `GitShim`, `HookRunner`, `PushValidator`, and `HermeticTestFirewall` short-circuit coding, file-edit, shell, Git, and test restrictions in `𝗙` without running `FREESTYLE_PRESERVED_PRE_TOOL_MODULES` (automated `GIT_OPTIONAL_LOCKS=0` replaces manual `--no-optional-locks`), while preserving `FREESTYLE-AGENT-ENABLE-GATE`, formal reviewer read-only isolation (`REVIEWER-ISOLATION-GATE` for `arch-auditor` and `upwork-aa`), `EXEC-3` browser isolation, and Zero User Friction (no OS ACLs/Read-Only attributes on user journals or worktrees).  
1. **Batched Python inspection against context compaction:** prefer compact read-only Python scripts (AST, JSON, and SQLite `?mode=ro` queries, using system `$TEMP`/`/tmp` if scratch space is needed) over long chains of single-file reads to avoid `CHECKPOINT` context compaction.  
1. **Clean chat output and automatic `ꙮ` journaling:** respond directly in chat using whatever structure fits the question (prose, lists, Markdown tables, clickable links) without `scratch/answer-*`, `answer-prepare`, or status footers; `StopGate` automatically records the verbatim request/response pair in `ꙮ/{≻,≺}` with `"status": "delivered"` and `"Provenance": "freestyle_mode"` and synchronizes the conversation title.  
<!-- 2026-12-30 "Document unified manual journal topology, coordinate grammar, and journal-read CLI": https://github.com/dmitry-ai/harness/issues/1422 -->  
1. **Read-only automated and manual journal inspection:** use `harness.py journal-read` / `journal-resolve` (with repeatable `--map <PROJ>=<PATH>` for cross-project coordinates; no static aliases) to read `ꙮ/{≻,≺}`, `🕮/ꙮM/{≻,≺}`, and `🕮/ꙮL` directly; sibling-project isolation in `FreestyleReadOnlyGuard` is scoped to `proposals/daily/` while permitting read-only journal access across non-daily projects.  

## 3. Analytical Subagents (`ORACLE` and Advisory `STRATEGIST`)

1. **`freestyle-oracle` (`ORACLE` role):** invoke the cross-platform read-only `freestyle-oracle` subagent ([freestyle-oracle-protocol.md](../../agents/freestyle-oracle-protocol.md)) for parallel or deep read-only research; concurrency is unlimited inside user `/df--freestyle` chats and quota-gated in strict parents (`1` active instance by default, expanding to `max_concurrent_workers` only when 5h and weekly quotas pass).  
1. **Proactive `arch-strategist --advisory`:** consult `arch-strategist` before architectural divergence via `harness.py arch-prepare-pivot --advisory [--technical-context ...]` and `harness.py arch-record-pivot --advisory`, storing the validated report in `pivots/advisory-<id>-report.json` without `git reset --hard` or `PIVOT_BUILDER_REQUIRED`.  