<!-- 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028 -->  
# Architecture Grounding and Clean-Slate CEGAR Pivot Specification

This specification provides the uncompressed canonical contract backing [ARCH-1](../../rules/12-architecture.md#arch-1) and [ARCH-2](../../rules/12-architecture.md#arch-2), complementing the operational workflow in [df-architecture](../../skills/df-architecture/SKILL.md).  

## ARCH-1

1. Ground every software architecture decision, design proposal, structural parent GitHub issue, and structural code change in canonical Software design patterns or architectural styles from [patterns-catalog.json](../architecture/patterns-catalog.json).  
1. Document all six GoF specification fields (`Pattern`, `Category`, `Intent`, `Participants`, `Collaboration`, `Consequences`) for each applied pattern, or declare a four-field `idiom_exception` (`Pattern`, `Native Construct`, `Rationale`, `Participants`) when a native language construct genuinely displaces GoF boilerplate.  
1. Include `## Paradigm Matrix` (`>= 3` genuinely orthogonal alternatives spanning `>= 3` distinct `ParadigmInvariantSpecification.BOUNDARY_CLASSES`, with zero strawman or constraint-violating decoys) and `## System Invariants` (all five canonical invariants with `>= 20`-character rationales) on multi-module (`>= 3` production modules), hook/registry, and regression-escalated designs.  
1. Never build natural-language parsers (NLP libraries, prose/intent regular expressions, or phrase-matching tables) inside Harness (`NlParserBanSpecification`); route user directives exclusively through `PolicyCompilerService` and the unified `AspectRegistry`.  

## ARCH-2

1. Verified zero-code-write analytical turns (`ReadOnlyTurnSpecification`) execute deterministic Tier-0 checks only (`SpecValidator` and `ParadigmInvariantSpecification`, `0` LLM audits), filing `Status: design_draft` (or fatigued `Status: triage_only`) parent issues that lock code edits, child issue creation, and commits until upgraded with an approved design.  
1. Bounded linked worktrees (`<= 8` logical production units per `WorktreeAuditPolicy`) verify targeted module tests, `CodeSizeChecker`, `HookStartupBudgetSpecification`, and `xref-check` first, then run one unified `arch-prepare --kind code_diff --spec-file <spec>` audit (`DELTA_CHECKLIST`, Tier-0 AST manifest, optional ADR precedents) enforced across `ARCH-AUDIT-GATE`, `ANSWER_GATES`, `STOP_GATES`, and Git `pre-commit`.  
1. Verify factual disputes (`~80%` of auditor disagreements) deterministically in milliseconds via `harness.py arch-verify-factual-claim <repo> --file <rel> --claim symbol_exists|import_exists|sloc_budget` without spawning extra LLM rounds.  
1. Record explicit user-approved architectural dispute resolutions as immutable precedents (`{norm_path}|{symbol}|{violation_class}`) via `harness.py arch-record-adr-precedent <project> --artifact-key <key> --target <rel> --violation-class <class> --decision "<rationale >= 30 chars>"`.  
1. Clean-Slate CEGAR Pivot on linked-worktree divergence (`STRATEGIC_PIVOT_REQUIRED`, `MAX_AUTO_PIVOTS_PER_ARTIFACT = 1`):  
   - Run `harness.py arch-prepare-pivot <project> --parent <uuid> --repo <worktree> [--issue <url>]` to freeze the sterile pivot package.  
   - Invoke the read-only `arch-strategist` subagent (`STRATEGIST` role) with the exact `<= 320`-character prompt envelope from `arch-pivot-input`.  
   - Commit the bare JSON `StrategicPivotReport` via `harness.py arch-record-pivot <project> --report <path> --parent <uuid> --reviewer <strategist-uuid> --repo <worktree> --consume-input` (archiving the failed patch under `pivots/`, rolling back to `initial_base_commit_sha`, and superseding rolled-back findings).  
   - Render the clean-head builder prompt via `arch-pivot-builder-prompt`, delegate implementation to a fresh writable `BUILDER` subagent, and pass `--pivot-builder <child-uuid>` on the first post-pivot `arch-prepare`.  
1. Never bypass `arch-auditor` via pattern-washing, disguised refactors, or unjustified `idiom_exception` claims; resolve all blocking `significant` and `critical` findings on a fresh `package_sha256` before committing or landing.  