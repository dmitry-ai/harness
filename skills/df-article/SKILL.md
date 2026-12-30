---
name: df-article
description: "Writes and edits standalone technical articles in the df.tips/t/2725 format: two parts, addressable claims, reproducible evidence, and recommendations. Use for /df-article and work on such articles; use df-proposal for Upwork proposals."
---
# Article in the df.tips/t/2725 Format

Apply the [shared client text procedure](../../references/client-text/workflow.md), [shared review contract](../../references/client-text/review.md), and [Article Writing rules](../../rules/13-article-writing.md) (`ARTICLE-1`..`ARTICLE-3`).  
Shared contracts for evidence, permitted edits, file writing, and user responses reside exclusively there.  
Before drafting long-form analytical articles, read the [gold sample](references/2725.md) and [article format grammar](references/format.md) in full; for `mage2.pro/c/issues` bug reports, patches, and Q&A topics, follow [mage2pro-issues.md](../../references/article-writing/mage2pro-issues.md) and `Ⰿ/≻/♙/Writing Standards/mage2pro/readme.md` instead of the two-part analytical layout.  
The sample defines structural mechanics; never copy its facts or domain vocabulary into another project.  

Establish the goal: what the reader must understand or execute.  
Select the recommendations first, and then the observations and inferences required to support them.  
Part I contains those premises and the facts that directly answer the goal; Part II contains actionable steps backed by Part I premises.  
Do not dump the entire KB into the article.  
Every paragraph must contribute necessary new substance.  

Tool: `python <agents>/scripts/df_article.py`, where `<agents>` is the canonical `.agents` directory.  
`source` converts numbered headings into symbolic keys: headings `## @routes`, children `### @routes.invalid`, references `§@routes`, ranges `§§@routes-@crawl`, and anchor links `(#@routes)`.  
`render` computes numbers and links, preserves the existing anchor style including `<a name='§I.4.1'></a>`, and fails if any reference points to a deleted key.  
References to external standards, code literals, and verbatim quotes remain untouched.  
Use `render --diff` to preview a proposal and `render -o` to write a separate candidate file; the shared `apply` operation writes the registered target document.  

Upwork proposals use their own skill [df-proposal](../df-proposal/SKILL.md); letters use the shared procedure with `kind=letter` and the user-specified layout.  
<!-- 2026-12-30 "Synchronize normative rules, skills, and protocols for freestyle mode, isolated ORACLE/AA, and AF retirement": https://github.com/dmitry-ai/harness/issues/1355 -->  
Start with `begin` for the current instruction, prepare a separate candidate verified via `check` (scope, claim map, primary grounds, and command replay) and `review-prepare` (deterministic `Tier-0` link pre-flight), pass single isolated read-only `upwork-aa` adversarial falsifier review for substantive revisions before `apply`, validate the user reply via `response --against` built from the actual diff and operation receipts without editing unrelated texts, and record the exact journal.  
