---
name: df-architecture
description: "Enforces grounding software architecture decisions, design proposals, structural GitHub issues, and structural code changes in canonical Software design patterns with independent read-only arch-auditor verification; applies automatically under ARCH-1/ARCH-2 and via /df-architecture."
---
<!-- 2026-11-26 "Add software design patterns normative contract and catalog": https://github.com/dmitry-ai/harness/issues/344 -->  
# Software Design Patterns and Architecture Auditing

This skill codifies the full Harness architecture protocol backing [ARCH-1](../../rules/12-architecture.md#arch-1) and [ARCH-2](../../rules/12-architecture.md#arch-2).  
Every software architecture decision made or proposed by an agent must be grounded in and explicitly described through established Software design patterns and architectural patterns/styles cataloged in [patterns-catalog.json](../../references/architecture/patterns-catalog.json).  

## 1. Normative Pattern Taxonomy

Canonical categories follow the Wikipedia Software design pattern reference (`https://en.wikipedia.org/wiki/Software_design_pattern`):  

1. **Creational** (`#Creational`): object and dependency creation mechanisms (for example Abstract Factory, Builder, Dependency Injection, Factory Method, Lazy Initialization, Object Pool, Prototype, Singleton).  
1. **Structural** (`#Structural`): module, class, and interface composition (for example Adapter, Bridge, Composite, Decorator, Facade, Flyweight, Module, Proxy).  
1. **Behavioral** (`#Behavioral`): responsibility delegation and interaction protocols (for example Chain of Responsibility, Command, Interpreter, Iterator, Mediator, Memento, Null Object, Observer, Specification, State, Strategy, Template Method, Visitor).  
1. **Concurrency** (`#Concurrency`): parallel and asynchronous coordination (for example Active Object, Double-Checked Locking, Guarded Suspension, Lock, Messaging, Monitor Object, Proactor, Reactor, Read-Write Lock, Scheduler, Thread Pool).  
1. **Architectural** (`#Related`): system-level software architecture patterns and styles (for example Layered Architecture, Hexagonal Architecture, Microkernel / Plugin Architecture, Event-Driven Architecture, Pipes and Filters, Model-View-Controller, Repository, Unit of Work, Intercepting Filter, Registry, Publish-Subscribe).  

Distinguish canonical design and architecture patterns from language-level implementation idioms.  

## 2. Mandatory Pattern Specification Format

In every structural parent GitHub issue (`## Architecture (Software Design Patterns)`), design plan, or architectural `/df-analysis` solution method (`M-*`), include all six GoF documentation fields (`#Documentation`) for each applied pattern:  

- **Pattern:** exact canonical pattern name (or registered alias) from [patterns-catalog.json](../../references/architecture/patterns-catalog.json).  
- **Category:** matching taxonomy category (`Creational`, `Structural`, `Behavioral`, `Concurrency`, or `Architectural`).  
- **Intent:** the concrete design problem or force the pattern resolves in this system.  
- **Participants:** exact module paths, classes, protocols, or functions implementing each pattern role.  
- **Collaboration:** how the declared participants interact and exchange state or control.  
- **Consequences:** concrete architectural benefits, trade-offs, and constraints accepted.  

Localized Russian field labels (`Паттерн`, `Категория`, `Назначение` / `Суть`, `Участники`, `Взаимодействие`, `Последствия`) are accepted equivalently.  
<!-- 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581 -->  
In comparative architectural designs or `/df-analysis` method evaluations (`M-*`) that mark one winning option (`(Selected)`, `(Выбранный)`, `(Целевая архитектура)`, or `## Architecture (Software Design Patterns)`) alongside rejected counter-options (`(Rejected)`, `(Отклонён)`, or `## Paradigm Matrix`), `SpecValidator` enforces the full six GoF fields only on the selected winner and excludes rejected alternatives from `declared_participants`.  
Multi-module (`>= 3` production modules), hook/registry, and regression-escalated `design` specifications must include `## Paradigm Matrix` (`>= 3` alternatives spanning `>= 3` distinct taxonomic boundary classes from `ParadigmInvariantSpecification.BOUNDARY_CLASSES`, rejecting degenerate same-class triplets such as `regex` vs. `shlex` vs. `split`) and `## System Invariants` covering all five canonical invariants (`source_of_truth_boundary`, `external_spec_conformance`, `producer_consumer_roundtrip`, `liveness_no_self_lock`, `runtime_budget`) with `>= 20`-character rationales (`not_applicable` permitted with concrete justification).  

## 3. Controlled `idiom_exception` Against Cargo-Cult Overengineering

Per Wikipedia `#Criticism` (including Peter Norvig's observation that 16 of 23 GoF patterns simplify or dissolve into first-class language constructs), never wrap trivial language primitives in artificial GoF boilerplate.  
When a native language feature (such as Python first-class callables, closures, decorators, `Protocol`, context managers, or generators) replaces classic GoF scaffolding, declare an explicit `idiom_exception` block containing four required fields:  

- **Pattern:** the canonical GoF pattern displaced by the native language construct.  
- **Native Construct:** the exact language feature replacing the pattern scaffolding.  
- **Rationale:** why adding classic GoF wrapper classes would introduce unjustified complexity (`>= 20` characters).  
- **Participants:** the exact concrete modules or functions using the native construct.  

Every `idiom_exception` remains subject to adversarial verification by `arch-auditor` to prevent disguised bypasses.  

## 4. Objective Structural Trigger Criteria

Deterministic Protection Proxy checks activate on concrete structural signals rather than isolated keywords:  

1. **Code triggers:** creating a new production module (`>= 10` executable SLOC or defining a class/public API), adding a new class / `Protocol` / `ABC`, introducing new cross-module imports, modifying Harness registries or hooks (`gates/`, `cli_registry.py`, `staged_gates.py`, `runtime.json` roles), or changing `>= 2` production files / `>= 30` executable SLOC.  
1. **Issue and response triggers:** parent GitHub issues proposing structural features or refactors, architectural `/df-analysis` solution methods (`M-*`) defining modules/classes/hooks/gates/APIs/layers/subsystems, or explicit `task_flags: ["architecture_change"]`.  

<!-- 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618 -->  
1. **Read-only analytical turns (zero LLM waterfall):** responses on verified zero-production-code-write turns (`ReadOnlyTurnSpecification`)—including `/df-analysis` reports containing `## 4` / `M-*` architectural recommendations—run deterministic Tier-0 checks only (`SpecValidator` plus `ParadigmInvariantSpecification`, `< 50` ms, `0` `arch-auditor` calls); parent GitHub issues filed on such turns use `Status: design_draft` (`problem-metadata --mode design_draft`, or `Status: triage_only` when fatigued), locking `Issue-First` inheritance, `--parent` child creation, and Git commits across `Service`, `IssueLintRunner`, `Linter`, `Builders`, `DfAnalysisValidator`, and `TurnAuditor` until upgraded with an approved `## Architecture (Software Design Patterns)` design.  
<!-- 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732 -->  
<!-- 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796 -->  
1. **Bounded worktree single-pass audit (`WorktreeAuditPolicy`):** for code-modifying tasks inside an isolated linked worktree touching at most `8` logical production units (thin procedural `scripts/agent_tools/**` re-exports without classes and `<= 40` SLOC count as `0` when paired with an edited `Df/Harness/**` module in the same worktree, and symmetric `scripts/Df/Harness/Platform/{Antigravity,Codex,OpenCode}/<SameClass>.py` adapters count as `1` logical unit), implement and verify targeted module tests (`pytest <file> -x`), `CodeSizeChecker`, `HookStartupBudgetSpecification`, and `xref-check` first (delegating the full test suite to `worktree-land` rather than running manual full-suite tests inside the linked worktree), then run one unified `arch-prepare --kind code_diff --spec-file <macro-spec>` (`unified_design: true`) audit instead of separate `design` and `code_diff` LLM cycles (an approved `unified_design` `code_diff` receipt also supersedes prior `design` findings on covered modules for the issue and its parent); large multi-track tasks are audited strictly one task per package rather than as monolithic multi-track bundles, and when splitting a cross-cutting contract across bounded child tasks without a shared `design` package, land strictly `Consumer-First (Expand -> Contract)` (merge backward-compatible downstream consumers with optional default parameters into `main` first, then switch producers).  

Trivial single-file bugfixes (`< 30` SLOC, no new classes, no new cross-module imports, no registry edits), test-only edits, and comment-only edits do not trigger mandatory `arch-auditor` review.  

## 5. Independent `arch-auditor` Falsifier Protocol

All architectural audits run through the dedicated read-only native subagent `arch-auditor` (`ARCH` role in `runtime.json`: `invoke_subagent` in Antigravity with `excludeDefaultComponents: true`, `spawn_agent` in Codex, `subagent` in OpenCode) without hidden CLI LLM sessions (`REVIEW-1`); isolated linked-worktree coding workers use the cross-platform `BUILDER` role (`code-worker` on Codex/OpenCode, `self` on Antigravity) strictly gated by `REVIEW-1` quota/concurrency policy (`SUBAGENT-CONCURRENCY-GATE`) and classified via `WorkerRoleClassifier`.  
Immutable packages, verdict receipts, convergence ledgers, and user ADR precedents live exclusively inside `<project>/ꘖ/data/arch-reviews/` (`FILE-5`, `FILE-6`).  

<!-- 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618 -->  
<!-- 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630 -->  
1. **Freeze package with acyclic Tier-0 preflight (`< 200` ms):** run `python <scripts>/harness.py arch-prepare <project> --parent <conversation-uuid> --kind code_diff|design|response [--spec-file <path>] [--response-file <path>] [--repo <path>] [--file <rel> ...] [--issue <url>] [--remediation-log <json>] [--remediation <ID=summary>] [--consume-input]` to run `PrePrepareStaticGate` (filtering strictly by selected winner specs via `SpecValidator.selected_spec_markdown` for both symbol verification and `EvidenceMementoHydrator`, enforcing SLOC and hook startup budgets via acyclic stdlib `lib/code_size_ops.py` and `lib/hook_budget_ops.py`, building `impact_manifest` with `target_neighbors` via `ImpactManifestBuilder`, preserving `partition_clusters` into `audit_clusters` without hard aborting above `8` modules, and embedding `ast_manifest` directly in the frozen package) and freeze the package under `package_sha256` and `module_hashes`.  
1. **Invoke neutral read-only auditor:** pass only the exact project root and frozen package path to `arch-auditor` without pre-filling `"approved"` or biasing the verdict.  
<!-- 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819 -->  
1. **Bounded Warm Delta Continuation (`max_warm_rounds = 2`):** when `arch-prepare` returns `convergence.warm_continuation.eligible: true` with an `active_reviewer_id` (within `<= 600` seconds of the previous verdict, `<= 50%` module rewrite, and without reviewer compaction), Round 2+ may wake that same `arch-auditor` via `send_message` (Antigravity), `subagent` with `sessionID` (OpenCode), or `python <scripts>/harness.py arch-dispatch <project> --package <rel> --parent <parent-uuid> --reviewer <reviewer-uuid>` before `send_input` (Codex); `EpistemicConvergenceGate` and `ReviewPromptPreToolGate` enforce neutrality and automatic cold-start fallback once warm bounds expire, and `arch-record-review` slices native proof verification from `last_reviewer_final_step`.  
1. **Verify package inside auditor:** `arch-auditor` runs `python <scripts>/harness.py arch-review-input <project> --package <rel-path>`, inspects `report_contract.canonical_rule_ids` and the frozen `ast_manifest`, `impact_manifest`, `audit_clusters`, `external_spec_excerpts`, `paradigm_matrix`, `declared_alternatives`, `accepted_adr_precedents`, and `delta_verify_context` (never manually recounting `CODE-1`–`CODE-4` SLOC or hook budgets already verified at Tier-0), and falsifies six violation classes:  
   - `missing_pattern`: architecture lacks canonical Software design / architectural pattern grounding.  
   - `pattern_washing`: declared `Participants` or `Collaboration` disagree with real classes, functions, or dependencies in code or design.  
   - `disguised_refactor`: structural change disguised as a minor fix or backed by an unjustified `idiom_exception`.  
   - `cargo_cult`: unnecessary GoF complexity where a simpler pattern or native language idiom is objectively better.  
   - `suboptimal_paradigm`: architecture selects the wrong source of truth, contradicts collected external specs, breaks producer-consumer round-trip invariants, risks self-locking liveness failures, or violates hook runtime budgets.  
<!-- 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724 -->  
   - `strawman_alternative`: a `## Paradigm Matrix` or candidate set pads alternatives with docs-only decoys, already-refuted checks, constraint-violating options, or weak sparring cards.  
1. **Single final verdict with closed `CANONICAL_RULE_IDS`:** `arch-auditor` returns one bare JSON verdict (`schema_version: 1`, `review_mode: "falsifier"`, `package`, `package_sha256`, `result`, `summary`, `pattern_checks`, `findings` using `"symbol"` and `"rule_id"` from `ReviewValidator.CANONICAL_RULE_IDS`, plus `"invariant_checks"` covering all five canonical invariants whenever `paradigm_invariants_required` is `true`) directly in its final native response without code fences or `send_message` duplication.  
1. **Record verified verdict and bounded `<= 2`-round delta convergence:** run `python <scripts>/harness.py arch-record-review <project> --report <path> --parent <parent-uuid> --reviewer <reviewer-uuid> [--wait-timeout <S>] --consume-input`, which persists through `ReviewLedgerWriter` (`audit_duration_ms`, atomic index updates, `ConvergenceLedger`):  
   - **Round 1 (`full_falsifier`):** audits the full package, producing open blockers $F_1$ and `clean_module_hashes`.  
   - **Round 2 (`DELTA_CHECKLIST` / `DELTA_VERIFY`):** attaches frozen `round1_findings`, `spec_diff`, and sanitized `remediation_log` (`--remediation-log` / `--remediation`); blocking findings are scoped deterministically to $F_1$ or `changed_targets ∪ impact_neighbors(changed_targets) ∪ design_coparticipants`, routing unrelated clean-module observations to non-blocking `advisory_backlog` (only when `verdict_grounded` and clean hashes match).  
<!-- 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726 -->  
   - **Non-blocking multi-round convergence:** `MAX_ROUNDS = 2` (`+1` bonus round for a new regression in `changed_targets`) tracks telemetry and activates autonomous anti-repeat remediation guidance without imposing a hard round-cap lockout or forcing `--blocked-report`.  
1. **Verify factual claims and escalate normative disputes without a third LLM auditor:**  
   - **Factual claims (`~80%`):** run `python <scripts>/harness.py arch-verify-factual-claim <repo> --file <rel> --claim symbol_exists|import_exists|sloc_budget [--symbol <name>] [--limit <N>]` (`FactualClaimVerifier`) to verify AST symbols, imports, or `CODE-4` SLOC ratchets in milliseconds.  
<!-- 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726 -->  
   - **Normative architectural disputes (`~20%`):** unresolved `missing_pattern`, `overengineering`, `strawman_alternative`, or `suboptimal_paradigm` objections from Round 2 onward attach an optional non-blocking `adr_escalation_card` while keeping the ledger in `CONVERGING` so remediation can continue autonomously or record an explicit user-approved decision as an immutable precedent (`{norm_path}|{symbol}|{violation_class}`) in `accepted_adr_precedents` via `python <scripts>/harness.py arch-record-adr-precedent <project> --artifact-key <key> --target <rel> [--symbol <name>] --violation-class <class> --decision "<rationale >= 30 chars>" [--issue <url>] [--conversation <uuid>]` (`AdrPrecedentStore`).  
1. **Abort deadlocked dispatches (`DispatchAborter`):** when a dispatched `arch-auditor` crashes or fails read-only isolation / prompt-bias trace checks (`dfh_review_trace_defects`) so `arch-record-review` cannot accept it, run `python <scripts>/harness.py arch-abort-dispatch <project> --package <ref> --parent <parent-uuid> --reviewer <reviewer-uuid> --reason "<reason>"` to transition `DISPATCHED -> ABORTED` and consume that `reviewer_id`.  
1. **Inspect status:** run `python <scripts>/harness.py arch-check <project> [--repo <path>] [--response-file <path>] [--issue <url>] [--parent <uuid>]` at any time for read-only diagnostics.  
<!-- 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828 -->  
1. **Clean-Slate CEGAR Pivot (linked worktrees, `MAX_AUTO_PIVOTS_PER_ARTIFACT = 1`):** when `PivotDivergenceSpecification` detects genuine Lyapunov divergence on a linked worktree (`STRATEGIC_PIVOT_REQUIRED`, protecting healthy `1 -> 1 -> 1` refinement with `repeat_streak == 0`), freeze a sterile package via `python <scripts>/harness.py arch-prepare-pivot <project> --parent <uuid> --repo <wt> [--issue <url>]`, invoke read-only `arch-strategist` (`STRATEGIST` role) with the exact `<= 320`-character prompt envelope (`arch-pivot-input`), and commit the bare JSON `StrategicPivotReport` via `python <scripts>/harness.py arch-record-pivot <project> --report <path> --parent <uuid> --reviewer <strategist-uuid> --repo <wt> --consume-input` (atomically archiving the failed patch under `pivots/`, rolling back to `initial_base_commit_sha`, superseding rolled-back module findings, recording optional `scoped_boundary_ruling`, and clearing `active_reviewer_id`); render the clean-head builder prompt via `arch-pivot-builder-prompt`, delegate implementation to a fresh writable `BUILDER` (`self` on Antigravity, `code-worker` on Codex/OpenCode), and pass `--pivot-builder <child-uuid>` on the first post-pivot `arch-prepare` (`PIVOT_ESCALATION_READY` permits controlled `--blocked-report` escalation only after `TRUE_NORM_CONFLICT` or post-pivot divergence with all sibling issues closed).  

Any `needs_changes` verdict or open `significant`/`critical` finding (not covered by `accepted_adr_precedents` or superseded by an approved `unified_design` receipt) keeps `ARCH-AUDIT-GATE` (`PreToolUse` priority `105`), `ANSWER_GATES`, `STOP_GATES`, and Git `pre-commit` closed until resolved on a new `package_sha256`.  
Unchanged production modules whose content SHA-256 already carries an `approved` receipt are served from the `module_hashes` cache to avoid redundant auditor turns.  
<!-- 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629 -->  
Calling `answer-prepare --blocked-report` due to `CONTEXT_ROTATION_REQUIRED`, `compaction_context_rotation`, `autonomous_context_rotation`, context compaction, or step/compaction budget ceilings is strictly prohibited and rejected by `AnswerPreparer` (`dfh_blocked_report_issues`).  
When context compacts or an artifact hits `repeat_streak >= 2`, recover autonomously inside the active turn via `recover-checkpoint`, a behavioral Red-First test, subtask decomposition, or delegating the fix to a child `self` subagent (`invoke_subagent`).  
