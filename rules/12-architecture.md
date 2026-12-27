---
trigger: always_on
description: "Software design pattern grounding and independent architecture auditor invariants"
---
# Architecture
## ARCH-1
Ground architectural decisions, proposals, parent issues, and structural code in canonical patterns per [df-architecture](../skills/df-architecture/SKILL.md) (read for architecture/code) and [patterns-catalog.json](../references/architecture/patterns-catalog.json).  
Specify `Pattern`, `Category`, `Intent`, `Participants`, `Collaboration`, and `Consequences`, or a justified `idiom_exception` for native constructs.  
Never build natural-language parsers (NLP libraries, prose/intent regexes, or phrase-matching tables) in Harness (`NlParserBanSpecification`); route user directives through `PolicyCompilerService` and unified `AspectRegistry`.  
## ARCH-2
Read-only analytical responses run Tier-0 checks only (`0` LLM audits), filing `design_draft` (or fatigued `triage_only`) parent issues locking code/child edits until implementation.  
Bounded worktrees (`<= 8` files) run one unified `code_diff`+`design` `arch-auditor` pass (`DELTA_CHECKLIST`, Tier-0 AST, ADR) via `ARCH-AUDIT-GATE`, `ANSWER_GATES`, `STOP_GATES`, and `pre-commit`; on linked-worktree divergence (`STRATEGIC_PIVOT_REQUIRED`), run the Clean-Slate CEGAR Pivot (`arch-prepare-pivot` -> `arch-strategist` -> `arch-record-pivot` -> `--pivot-builder`) per [architecture-and-pivots.md](../references/rules/architecture-and-pivots.md#arch-2) when resolving audit blockers or ADR disputes.  
Never bypass `arch-auditor` via pattern-washing or disguised refactors; resolve blocking findings first.  
Parent `design` slices (`<= 8`) enforce `SubtaskSliceSpecification` and `bundled_concerns`, complementing `Linter.lint_issue_scope`.  
