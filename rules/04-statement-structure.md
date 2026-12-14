---
trigger: always_on
description: "Typed facts, mandatory multi-hypothesis/method /df-analysis, DOC-4 layout, and DOC-5 problem analysis"
---
# Statements
## DOC-1
Separate observation, source wording, hypothesis, implication, and recommended action; co-occurrence never proves causation, and an agent KB entry or high expert score never promotes a supposition to a fact.  
Every number, count, date, or interval in a verified `observation` or `client_report` must appear literally in the primary quote or follow from a verified calculation; frame inferred scope qualifiers as hypotheses (`H-*`).  
## DOC-2
Presume no single unambiguous solution unless inspection proves `VERIFIED_CAUSE` (`1` cause, `>= 85%`, `Proof:`, `primary_inspection_step_count >= 1`) or `VERIFIED_CLEAN` (`"Issue": null`); follow [df-analysis](../skills/df-analysis/SKILL.md) without sparring cards.  
Give each `H-*` `Status` (`verified`/`hypothesis`/`unverified_check`), **essence** + link ([LINK-1](02-link-standards.md#link-1)), **for**, **against**, and **expert plausibility in %**; `OPEN_UNCERTAINTY` (`>= 2`, `>= 15%`, `Discriminating Check:`) caps `unverified_check`/`not_found` at `<= 75%`, moving refuted vectors to `Excluded Checks` without `%`.  
Never assume `50/50` from ignorance or normalize to `100%`; `"no misconceptions established"` / `"cause not established"` are valid.  
## DOC-3
Give each admissible `M-*` `Status` (`selected`/`viable`), `Target Cause` covering all `H-*`, **essence**, **for**, **against**, **score in %** (basis, applicability, verification); ban `rejected`, symptomatic, or constraint-violating decoys.  
Use [df-analysis](../skills/df-analysis/SKILL.md) regimes (`SINGLE_CANONICAL_FIX`, `DOMINANT_PARADIGM`, `ORTHOGONAL_REMEDIATION_SET`, `PARETO_TRADEOFF` `>= 50%` with `Winning Axis:` and unique `Switch Condition:`); move discarded options to `Excluded Options` without `%`.  
Private console unavailability never downgrades proven public facts; out-of-root recommendations require the [FILE-6](01-file-boundaries.md#file-6) banner after the heading.  
## DOC-4
Number every response heading in one continuous hierarchy (`# 𝙸`/`# I` -> `## 1` -> `### 1.1` or `# 1` -> `## 1.1`, monotonic from `#`; `heading_numbering`).  
Forbid Markdown tables; start each sentence on a new line with two trailing spaces (`  \n`, hard break), no blank lines inside a paragraph.  
Use lists only for homogeneous enumerations or when instructed; keep stable IDs unrenumbered when sorting, show code output, and extract reusable code to shared tools.  
## DOC-5
For any defect, failure, or architectural problem, apply [df-analysis](../skills/df-analysis/SKILL.md) with hierarchical headings (flat `# 0`..`# 4` is forbidden):  
1. Mixed task+defect turns: split into `# 𝙸. Что сделано` (`# I. Completed Work`) and `# 𝙸𝙸. Новые проблемы` (`# II. New Problems`), with each defect as `## N. <Problem>` and `### N.1` Metadata, `### N.2` Description (verbatim diagnostics), `### N.3` Causes ([DOC-2](#doc-2) + owner), `### N.4` Culprit (provenance, test escape, Journal `ꙮ`), `### N.5` Solutions ([DOC-3](#doc-3), [FILE-6](01-file-boundaries.md#file-6)), `### N.6` Plan.  
1. Standalone analyses: emit four separate tracks (`# 𝙸.`..`# 𝙸𝚅.` -> `## 0`..`## 4` or `# 1.`..`# 4.` -> `## N.0`..`## N.4`, never merged): Primary (`§1`), Culprit (`§2`), Test Escape (`§3`), Journal `ꙮ` / `Stop Gate` ([FILE-3](01-file-boundaries.md#file-3), `§4`).  
Each metadata block (`### N.1` / `## 0`) uses tab-indented `json` from `harness.py problem-metadata` with `"Issue"` set to a unique, saved, `open`, unparented, non-foreign parent GitHub issue for that defect (`--no-issue`/`null` only for non-GitHub workspaces or verified-clean audits).  
