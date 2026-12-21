---
name: df-analysis
description: "Mandatory multi-hypothesis and multi-method analytical framework for all analytical tasks (§1) and autonomous four-track complex problem analysis (§2: separate five-section analyses for the primary problem, culprit attribution, test/verification escape, and Journal/reporting integrity); applies automatically without reminders and via /df-analysis."
---
<!-- 2026-11-24 "Create /df-analysis skill and codify mandatory analytical rules": https://github.com/dmitry-ai/harness/issues/182 -->  
# Analytical Framework and Complex Problem Analysis

This skill codifies the mandatory Harness analytical contract ([DOC-2](../../rules/04-statement-structure.md#doc-2), [DOC-3](../../rules/04-statement-structure.md#doc-3), [DOC-4](../../rules/04-statement-structure.md#doc-4), [DOC-5](../../rules/04-statement-structure.md#doc-5)).  
Agents apply it automatically without user reminders, and users can invoke `/df-analysis` (or `$df-analysis` in Codex) to reference either mode directly.  
Determine automatically from the task whether the work is a General Analytical Task (§1) or a Complex Problem Analysis (§2).  

<!-- 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720 -->  
## 1. Epistemic and Pareto Candidate Admissibility Contract

Every analytical task is presumed to have no single unambiguous solution unless direct primary inspection proves one cause (`VERIFIED_CAUSE`) or verifies a clean audit track (`VERIFIED_CLEAN` with `"Issue": null`).  
Never manufacture weak sparring hypotheses (`< 15%` or `refuted`) or rejected, symptomatic, or constraint-violating decoy methods to satisfy an artificial item count.  
Use the explicit typed regimes below for both General Analytical Tasks (§1) and Complex Problem Analyses (§2), validated automatically without user reminders.  

### 1.1 Hypothesis Regimes and Template (`H-*`)

1. **`VERIFIED_CLEAN` (only `DOC-5` tracks with `"Issue": null`):** declare `Status: verified_clean` in the root-cause section with `0` `H-*` cards.  
1. **`VERIFIED_CAUSE` (`1` proven cause, no sparring `H-2`):** declare `Status: verified`, `Plausibility >= 85%`, a primary source link, verbatim diagnostic evidence, and `Proof:` (`Подтверждение:`, `>= 25` chars), backed by `primary_inspection_step_count >= 1` in turn telemetry; record honest caveats inside `Arguments against` of `H-1`.  
1. **`OPEN_UNCERTAINTY` (`>= 2` live competing hypotheses):** each `H-*` declares `Status: hypothesis` or `Status: unverified_check`, `Plausibility >= 15%`, and `Discriminating Check:` (`Проверка для верификации:`); every `unverified_check` card is strictly capped at `<= 75%`.  
1. **`Excluded Checks` (`Исключённые проверки`):** move refuted or `< 15%` vectors out of `H-*` into a concise auxiliary subsection with at most one line per vector and no `%` scores.  

For every active hypothesis (`H-*`), always specify all required fields per [DOC-2](../../rules/04-statement-structure.md#doc-2):  

- `Status:` (`verified`, `hypothesis`, or `unverified_check`).  
- `Essence:`, including a clickable link to the primary evidence, source file, or documentation anchor.  
- `Arguments for:`, backed by verbatim quotes and links.  
- `Arguments against:`, including counterevidence, competing alternatives, or explicit documented absence/unavailability of verification (`not_found` / `unavailable`, capped at `<= 75%`).  
- `Proof:` (`>= 25` chars for `VERIFIED_CAUSE`) or `Discriminating Check:` (for `OPEN_UNCERTAINTY`).  
- `Plausibility:` in `%` with an explicit assessment basis (without assuming `50/50` from ignorance or artificially normalizing scores to `100%`).  

### 1.2 Solution Method Regimes and Template (`M-*`)

Every active `M-*` card must obey strict admissibility at any percentage (`0%..100%`):  

- Active cards must declare `Status: selected` or `Status: viable` (or `preventive` only inside a `"Issue": null` `no_remediation_required` track); `rejected` / `constraint_violated` statuses inside `M-*` are forbidden.  
- Non-systemic and symptomatic decoys (`manual workaround`, `docs/rules only` for a code defect, `disable/weaken gate`, `raise timeout / sleep`, `do nothing / wait`), explicit confessions of violating user constraints, and affirmative mutations of user-prohibited targets from `requests` (without preservation qualifiers such as `preserving` / `without changing`) are strictly forbidden.  
- Whenever active `H-*` cards exist, every `M-*` declares `Target Cause: H-*`, and the union of `Target Cause` across active `M-*` must cover every active `H-*`.  

Select the matching remediation regime (evaluated independently per distinct `Target Cause` group under `ORTHOGONAL_REMEDIATION_SET`):  

1. **`VERIFIED_CLEAN` (`"Issue": null` only):** declare `Mode: no_remediation_required` with `0` required `M-*` cards (at most `1` optional `Status: preventive` card).  
1. **`SINGLE_CANONICAL_FIX` (`1` method):** permitted when the user did not request comparing options and scope stays below `ParadigmInvariantSpecification` scale (`< 3` production modules, no registry/hook change, no regression genealogy escalation), covering either `VERIFIED_CAUSE` or a convergent fix across `OPEN_UNCERTAINTY` (`Target Cause: H-1, H-2`); requires `Status: selected`, `Mode: single_canonical_fix`, `Why No Fork:` (`>= 25` chars), and a full six-field `ARCH-1` GoF block whenever `TriggerClassifier` fires locally on `1`–`2` modules.  
1. **`DOMINANT_PARADIGM` (`1` method + `Paradigm Matrix`):** permitted at `#581` architectural scale when `>= 2` orthogonal `BOUNDARY_CLASSES` alternatives are falsified in `Paradigm Matrix` with `Boundary Class:` and `Violated Invariant:` (without `%`), leaving a single `M-1 (Selected)` (`Mode: dominant_paradigm`) with full six-field `ARCH-1` GoF fields and `System Invariants`.  
1. **`PARETO_TRADEOFF` (`>= 2` viable methods for the same `Target Cause`):** required when the user requests option comparison or `>= 2` approaches satisfy all hard invariants; every card requires `Status: selected | viable`, `Score >= 50%`, systemic `Winning Axis:` (`>= 10` chars), and pairwise-unique `Switch Condition:` (`>= 25` chars).  
1. **`Excluded Options` (`Отклонённые варианты`):** record discarded options in at most one line each without `%` outside `M-*`; `grounding_md` excludes them from active cards, `EpistemicRegimeSpecification`, and `ScatterBannerAuditor`.  

For every active solution method (`M-*`), specify all required fields per [DOC-3](../../rules/04-statement-structure.md#doc-3):  

- `Status:`, `Target Cause:`, and regime-specific fields (`Mode:` + `Why No Fork:`, or `Winning Axis:` + `Switch Condition:`).  
- `Essence:`, describing the concrete systemic mechanism linked to the target cause or task.  
- `Arguments for:`, grounded in architecture and observed evidence.  
- `Arguments against:`, stating trade-offs, risks, and applicability limitations.  
- `Score:` in `%` with an explicit evaluation criterion, basis, and observable verification condition.  
<!-- 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581 -->  
- When comparing architectural solution methods (`M-*`), distinguish competing approaches across orthogonal architectural boundary classes (`ParadigmInvariantSpecification.BOUNDARY_CLASSES`) rather than minor variations within one parser/patching class, and reserve full six-field GoF blocks (`ARCH-1`) for the explicitly marked winning option (`(Selected)` / `(Выбранный)` / `(Целевая архитектура)`).  
<!-- 2026-11-24 "Add FILE-6 warning banner rule for out-of-workspace file-scattering recommendations": https://github.com/dmitry-ai/harness/issues/200 -->  
- Mandatory warning banner per [FILE-6](../../rules/01-file-boundaries.md#file-6): whenever an active candidate method proposes creating, moving, or storing project or tool files outside the project root across the user's computer (such as `%LOCALAPPDATA%`, `%APPDATA%`, `%TEMP%`, `/tmp`, `%ProgramData%`, `%USERPROFILE%`, `$HOME`, `~/`, or `../`), begin the method immediately after its heading with the verbatim uppercase `FILE-6` banner.  

### 1.3 General Response Requirements

1. Prove every substantive claim with verbatim quotes and links right next to them ([LINK-1](../../rules/02-link-standards.md#link-1), [VERIFY-1](../../rules/05-verification-audit.md#verify-1)).  
1. Cite documentation down to an existing `#anchor` ([LINK-2](../../rules/02-link-standards.md#link-2)); if no anchor exists, record an explicit `anchor_exception` naming the section title and saved observation.  
1. Never use Markdown tables ([DOC-4](../../rules/04-statement-structure.md#doc-4)); start every sentence on a new line with CommonMark two-space hard line breaks (`  \n`).  
<!-- 2026-12-07 "Codify unified hierarchical heading numbering across Harness normative rules": https://github.com/dmitry-ai/harness/issues/587 -->  
1. Give every section heading across the response one continuous hierarchical identifier (`Roman-Part` `# 𝙸.` / `# I.` -> `## 1.`..`## N.` -> `### 1.1.`.. with optional `/𝐴`..`/𝑍` annexes, or `Arabic-Decimal` `# 1.`..`# N.` -> `## 1.1.`.. -> `### 1.1.1.`.., starting at `#` with monotonic `+1` nesting; enforced by `heading_numbering` via `HeadingNumberingSpecification`).  
1. Reply in the user's language (`TEXT-1`), adapting section headings to the response language while preserving exact section numbers and JSON keys.  

## 2. Complex Problem Analysis

<!-- 2026-11-25 "Require separate companion /df-analysis tracks for every complex problem analysis": https://github.com/dmitry-ai/harness/issues/249 -->  
<!-- 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428 -->  
Apply this hierarchical protocol autonomously, without reminders, whenever you encounter or investigate any failure, defect, hook denial, unexpected tool error, regression, stalled turn, or architectural problem.  
Flat level-1 heading flattening (placing `# 0`, `# 1`, `# 2`, `# 3`, `# 4` at level 1 as flat siblings alongside task headings or track separators) is strictly prohibited.  

### 2.1 Mixed Task-Plus-Defect Turns (`# 𝙸. Что сделано` / `# 𝙸𝙸. Новые проблемы`)

<!-- 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808 -->  
When an agent discovers one or more new problems while executing a user task, isolate the problem report into a structurally separate top-level section with strictly monotonic heading nesting (two core level-1 `#` headings `# 𝙸.` / `# 𝙸𝙸.`, plus optional trailing companion `# 𝙸𝙸𝙸.` / `# 𝙸𝚅.` sections for «Целостность журнала» and «Работа с командной строкой»):  

```markdown
# 𝙸. Что сделано
## 1. <Completed work item 1>
...
## 2. <Completed work item 2>
...

# 𝙸𝙸. Новые проблемы
## 1. <Problem 1 title>
### 1.1. Метаданные
### 1.2. Описание
### 1.3. Причины
### 1.4. Виновник
### 1.5. Способы устранения
### 1.6. Рекомендуемый план устранения
## 2. <Problem 2 title>
...
```

Localized English headings (`# I. Completed Work` / `# II. New Problems` -> `## N. <Problem>` -> `### N.1. Metadata`, `### N.2. Description`, `### N.3. Causes`, `### N.4. Culprit`, `### N.5. Solutions`, `### N.6. Recommended Remediation Plan`) and ASCII `I`/`II` or Roman `Ⅰ`/`Ⅱ` prefixes are accepted equivalently.  
Inside each `## N. <Problem>` block:  
1. `### N.1. Метаданные` (`Metadata`): tab-indented fenced `json` generated via `harness.py problem-metadata` referencing a brand-new, unique, `open`, unparented parent GitHub issue created in the current turn (`null` is prohibited in GitHub-tracked workspaces for newly discovered problems).  
1. `### N.2. Описание` (`Description`): concrete failure symptoms with verbatim diagnostic messages, exit codes, tracebacks, or hook rejections.  
1. `### N.3. Причины` (`Causes`): typed root-cause analysis per §1.1 (`#### N.3.1. H-N-1` for `VERIFIED_CAUSE` or `#### N.3.1. H-N-1`, `#### N.3.2. H-N-2`, … for `OPEN_UNCERTAINTY`, plus `Excluded Checks` without `%` when needed) and explicit source-project attribution (identifying the true architectural owner, often `dmitry-ai/harness`).  
1. `### N.4. Виновник` (`Culprit`): accountable provenance (who/what introduced or triggered the defect), why existing tests/gates missed it, and Unified Journal `ꙮ` (`FILE-3`) reporting integrity status.  
1. `### N.5. Способы устранения` (`Solutions`): admissible systemic solutions per §1.2 (`#### N.5.1. M-N-1` under `SINGLE_CANONICAL_FIX` / `DOMINANT_PARADIGM`, orthogonal `Target Cause` groups, or `>= 2` Pareto competitors `#### N.5.1. M-N-1`, `#### N.5.2. M-N-2`, … with `ARCH-1` patterns and mandatory `FILE-6` warning banner when applicable).  
1. `### N.6. Рекомендуемый план устранения` (`Recommended Plan`): concrete next-step remediation plan linked to the open parent issue.  
<!-- 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808 -->  
Clean companion tracks («Целостность журнала» / `Journal & Reporting Integrity` and «Работа с командной строкой» / `Command-Line Hygiene`) may appear either as concise one-line `verified_clean` blocks under `# 𝙸𝙸. Новые проблемы` (`## N.`) or as trailing companion H1 sections (`# 𝙸𝙸𝙸.` / `# 𝙸𝚅.`); when real CLI/hook failures occurred in the turn (`exit_code != 0` outside expected Red-First TDD test runs, `PreToolUse` denials, or `timeout_fallback`), include a substantive 3-point Command-Line Hygiene analysis (where/what errors occurred, why they occurred, and how to eliminate them systemically).  
<!-- 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581 -->  
<!-- 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618 -->  
On zero-code-write analytical turns (`ReadOnlyTurnSpecification`), responses including `## 4` / `M-*` architectural recommendations are checked at deterministic Tier-0 only (`SpecValidator` + `ParadigmInvariantSpecification`, `0` LLM `arch-auditor` calls), and newly filed parent issues use `design_draft` mode (`"Mode": "design_draft"` via `problem-metadata --mode design_draft` and `Status: design_draft` in the parent issue); on fatigued or compacted mixed turns (`compaction` occurred or `tool_step_count >= 80`), incidental problems in `# 𝙸𝙸. Новые проблемы` may alternatively be filed in `triage_only` mode (`"Mode": "triage_only"` and `Status: triage_only`) recording verified forensics (`### N.1`–`### N.4`) without premature `### N.5`/`### N.6` or `## Architecture` patches.  
Both `design_draft` and `triage_only` keep `Issue-First` inheritance, child `--parent` creation, and Git commits blocked until an implementation turn upgrades the parent issue with `## Architecture (Software Design Patterns)` (verified across `Service`, `IssueLintRunner`, `Linter`, `Builders`, `DfAnalysisValidator`, and `TurnAuditor`).  

### 2.2 Mandatory Four Separate Analyses for Standalone Complex Incidents

For standalone complex problem analyses (without a separate `# 𝙸. Что сделано` implementation section), emit **four separate, independent hierarchical analyses** — never merge or collapse the three companion analyses into subsections or bullet points inside the primary problem analysis:  

1. **Analysis 1 — Primary Problem (`§1`):** Investigate the primary failure, defect, hook denial, unexpected tool error, regression, or architectural problem itself (symptoms and verbatim diagnostics, competing technical root causes, owning source project, and permanent systemic solutions).  
1. **Analysis 2 — Culprit and Provenance Attribution (`§2`):** Perform a separate hierarchical analysis establishing who or what specifically introduced, broke, or triggered the primary problem — down to concrete accountable provenance: exact agent (system, profile/instance, model, effort, `conversation_id`, `turn_key`, Journal step, primary vs. subagent) and/or human or external actor; exact commit SHA, GitHub Issue, runtime snapshot promotion, or configuration change; exact chronology; any warnings, hook errors, or prior failures ignored or concealed by the culprit; and the governance/promotion guardrails that failed to stop or surface the breakage.  
1. **Analysis 3 — Test and Verification Escape (`§3`):** Perform a separate hierarchical analysis establishing why existing automated tests, linters, hooks, CI, and verification gates failed to catch and block the culprit or defect before it occurred or shipped — quoting verbatim test run results/counts and diagnosing fixture blind spots, missing subprocess/latency/concurrency/end-to-end/contract invariants, narrow test scope, or bypassed/absent verification checks.  
<!-- 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808 -->  
1. **Analysis 4 — Journal, Reporting, and Observability Integrity (`§4`):** Audit the Unified Journal (`ꙮ`, [FILE-3](../../rules/01-file-boundaries.md#file-3)) and failure-reporting/observability circuit around the problem — verifying whether any affected agent or process bypassed `ꙮ`, omitted reports/errors, left orphaned entries in `turn-reservations.json` or open turns in `ꘖ/data/turns/`, failed-open in `Stop Gate`, or swallowed diagnostics.  
   Whenever a `FILE-3` Journal bypass, missing Journal record, or reporting breakdown occurred, file its own open parent GitHub Issue and emit a full `## 0..## 4` analysis; when zero `FILE-3` violations occurred, close this track concisely in **one single `verified_clean` line** (no JSON metadata block and no empty `## 0..## 4` subsections required; full `## 0..## 4` with `"Issue": null` remains accepted).  
1. **Analysis 5 — Command-Line Hygiene / «Работа с командной строкой» (`§5`, conditional):** Audit shell/CLI and hook execution during the turn — checking for real CLI/hook failures (`exit_code != 0` outside expected Red-First TDD `pytest`/`unittest` runs before production edits, `PreToolUse` denials, and `timeout_fallback` / watchdog timeouts).  
   When `0` real CLI/hook failures occurred, close cleanly in **one single `verified_clean` line** (no JSON metadata block and no `## 0..## 4` subsections required); when `>= 1` real CLI/hook failures occurred, one-line clean closure is rejected and a substantive 3-point analysis is required covering: (1) where and what errors occurred, (2) why they occurred, and (3) how to eliminate them systemically (no TTL expiration section is required).  

<!-- 2026-12-07 "Codify unified hierarchical heading numbering across Harness normative rules": https://github.com/dmitry-ai/harness/issues/587 -->  
Give each standalone track a numbered level-1 heading in one consistent family (`# 𝙸.`..`# 𝙸𝚅.`/`# 𝚅.` or `# I.`..`# IV.`/`# V.` with `## 0`..`## 4` and `### 2.1. H-*-1` / `### 4.1. M-*-1`, or Arabic `# 1.`..`# 4.`/`# 5.` with `## N.0`..`## N.4`, allowing one-line `verified_clean` closure on clean `§4`/`§5`), and namespace IDs per track (`H-1-1`/`M-1-1`..`H-5-1`/`M-5-1`).  
In GitHub-backed repositories, file a separate open parent GitHub Issue via [df-github-issue](../df-github-issue/SKILL.md) per distinct defect rather than reusing one issue across multiple blocks ([EXEC-5](../../rules/08-execution-and-tools.md#exec-5)).  

### 2.3 Required Five Nested Sections Inside Each Standalone Analysis (`## 0`..`## 4`)

#### `## 0.` Problem Metadata

Include a tab-indented fenced `json` block matching Harness Journal and GitHub issue metadata (`Time`, `Issue`, `Project`, `Journal`, `Agent`, `Trace`, plus optional `Source Project` when the symptom workspace differs from the owning project).  
The `"Issue"` key is mandatory and strictly validated by `ProblemIssueSpecification` in both `problem-metadata` and all response gates:  
1. Every distinct problem or defect track must carry its own pairwise-unique GitHub Issue URL (reusing the same URL across multiple blocks is rejected with `DUPLICATE_PROBLEM_ISSUE`).  
1. Every non-null `"Issue"` must exist in local saved API read-back Evidence (`issue-<N>.json`), have `state == "open"`, and be an unparented parent issue (`parent_number is None`); fabricated, closed, or child subtask issues are rejected (`UNVERIFIED_PROBLEM_ISSUE`, `CLOSED_PROBLEM_ISSUE`, `CHILD_PROBLEM_ISSUE`).  
1. Every non-null `"Issue"` must satisfy ownership provenance (`FOREIGN_PROBLEM_ISSUE`): newly discovered problems in `# 𝙸𝙸. Новые проблемы` must be newly created (`create`) in the active turn (never copying or fetching foreign-conversation or historical issues), and standalone analyses may reference a pre-existing open parent issue only when the user explicitly cited it in the request.  
1. Pass `--no-issue` (`"Issue": null`) only for non-GitHub workspaces or a verified-clean companion audit track where zero defect was established.  
Generate this block deterministically with:  

```text
python <scripts>/harness.py problem-metadata <project> --issue https://github.com/<owner>/<repo>/issues/<N> [--source-project <owning-project>] [--mode triage_only|design_draft] --format markdown
```

#### `## 1.` Problem Description

Describe the concrete failure symptoms, provenance evidence, test-escape evidence, or Journal/observability audit scope for this specific track.  
Quote every diagnostic message, exit code, stderr/stdout line, traceback, test summary, transcript line, reservation entry, or hook rejection verbatim using blockquotes, code fences, or `«...»` quotes; never paraphrase diagnostic text away.  

#### `## 2.` Root Cause Analysis

Answer what caused the problem reported in `## 1` of this analysis track.  
Apply the §1.1 Hypothesis Regimes strictly: declare `Status: verified_clean` (`0` `H-*`, only when `"Issue": null`), one proven `### 2.1. H-*-1` (`VERIFIED_CAUSE`, `>= 85%`, `Proof:`), or `>= 2` live competing hypotheses (`### 2.1. H-*-1`, `### 2.2. H-*-2`, … under `OPEN_UNCERTAINTY`, `>= 15%`, `Discriminating Check:`, `unverified_check <= 75%`), moving refuted vectors to `Excluded Checks` without `%`.  

#### `## 3.` Source Project Attribution

Explicitly establish which of our projects is the true architectural source of this track's problem.  
Never assume that the workspace where the failure surfaced owns the defect: bugs frequently originate in a higher-level shared project, very often Harness (`dmitry-ai/harness`) or a shared addon/library repository.  
Verify ownership boundaries against `paths.json`, repository roots, and actual source paths; when ownership itself is uncertain, evaluate candidate source projects as competing hypotheses per §1.1.  

#### `## 4.` Permanent Systemic Solutions

Answer how to eliminate this track's `## 1` problem permanently inside the `## 3` source project without one-off patches or brittle special-case workarounds.  
Apply the §1.2 Solution Method Regimes strictly: declare `Mode: no_remediation_required` (`"Issue": null` only), one `### 4.1. M-*-1` (`SINGLE_CANONICAL_FIX` or `DOMINANT_PARADIGM`), orthogonal `Target Cause` groups, or `>= 2` Pareto-viable methods (`### 4.1. M-*-1`, `### 4.2. M-*-2`, …, `>= 50%`, `Winning Axis:`, unique `Switch Condition:`), moving discarded approaches to `Excluded Options` without `%`.  

## 3. Deterministic Validation

<!-- 2026-11-25 "Require separate companion /df-analysis tracks for every complex problem analysis": https://github.com/dmitry-ai/harness/issues/249 -->  
<!-- 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428 -->  
<!-- 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720 -->  
Validate candidate analytical, mixed-turn, or four-track problem-analysis responses before `answer-prepare` using:  

```text
python <scripts>/harness.py analysis-check <project> --response-file <candidate.md> [--mode auto|general|problem]
```

<!-- 2026-12-07 "Codify unified hierarchical heading numbering across Harness normative rules": https://github.com/dmitry-ai/harness/issues/587 -->  
<!-- 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808 -->  
`analysis-check`, `answer-check`, `answer-prepare`, and `StopChecksGate` (`problem_report_check` with `analysis_quality` telemetry and `heading_numbering_check`) enforce typed epistemic and Pareto candidate admissibility (`CandidateItemParser`, `CandidateAdmissibilitySpecification`, `EpistemicRegimeSpecification`, `primary_inspection_step_count`), conditional one-line clean companion tracks and Command-Line Hygiene (`CommandHygieneAuditSpecification`), unified continuous hierarchical heading numbering (`heading_numbering` via `HeadingNumberingSpecification`), the Markdown table ban, documentation `#anchor`, `FILE-6` banner, hierarchical heading nesting (forbidding flat `# 0`..`# 4` heading spam), and `ProblemIssueSpecification` (uniqueness, Evidence presence, `state == "open"`, `parent_number is None`, and anti-foreign-issue provenance) across every problem block independently.  
