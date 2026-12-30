---
trigger: model_decision
description: "Read before drafting, editing, or publishing any technical article, bug report, or Discourse post on mage2.pro or df.tips (ARTICLE-1..ARTICLE-3 writing standards)"
---
# Article Writing
## ARTICLE-1
Before drafting, editing, or publishing any article, bug report, or Discourse topic on `mage2.pro` or `df.tips`, read and follow the canonical `mage2pro` Article Writing Standards (`Ⰿ/≻/♙/Writing Standards/mage2pro/readme.md`, `General.md`, `Discourse/Issues.md`, `Discourse/Analytical.md`) together with [mage2pro-issues.md](../references/article-writing/mage2pro-issues.md).  
Match the target genre explicitly: use the two-part addressable format (`df.tips/t/2725`, [df-article](../skills/df-article/SKILL.md)) for long-form analytical articles and the concise Discourse Q&A / Onebox format ([mage2pro-issues.md](../references/article-writing/mage2pro-issues.md)) for `mage2.pro/c/issues` bug and fix topics.  
Never mix narrative essay prose, unrequested background lectures, or speculative explanations into a `mage2.pro/c/issues` fix topic.  
## ARTICLE-2
Enforce Dmitrii Fediuk's corpus-verified formatting across every published post and standalone article:  
1. Start every prose sentence on its own physical line with two trailing spaces (`  \n`), forbidding multi-sentence single-line walls of text ([DOC-4](04-statement-structure.md#doc-4)).  
1. Use guillemets `«...»` for quoted titles, error messages, and UI labels; never use italics (`*...*`) for ticket or article titles.  
1. Use `**bold**` strictly for key values, versions (`**2.4.8**`, `Magento **≥ 2.4.9**`), counts, and primary terms; never write `**Lead-in label:** prose...` paragraphs and never wrap version numbers or HTTP status codes in inline code backticks (`` `2.4.8-p3` ``, `` `404` ``).  
1. Place referenced `github.com` blob, commit, and issue URLs on bare lines so Discourse renders syntax-highlighted Onebox previews; never write bare commit SHAs in backticks without clickable GitHub URLs, never append redundant `(Composer path: vendor/magento/...)` parentheticals beneath GitHub blob links, and keep sentences free of nested parenthetical clutter.  
1. Link internal `mage2.pro` topics via canonical short URLs (`https://mage2.pro/t/<id>` without `/topic/`), write ATX headings in sentence case without a trailing colon (`:`), and format every embedded code block strictly per [CODE-1](11-code-formatting.md#code-1) and [CODE-2](11-code-formatting.md#code-2) (tabs, single quotes by default, Yoda comparisons, zero blank lines, zero copied upstream filler comments).  
## ARTICLE-3
Follow the Discourse Q&A architecture on `mage2.pro/c/issues`:  
1. For question-titled topics (`How to ...?`, `How did I ...?`, `How to prevent ...?`), keep **Post #1** minimal (problem statement, GitHub issue/commit Onebox, screenshot, or parent topic link — never embedding the fix or `Replace ... with` block in Post #1), publish the solution in **Post #2** marked as the Discourse **Accepted Answer**, and place sibling version links (`See also:`) or call stacks in separate sequential replies.  
1. For declarative core bug topics (`` `Class::method()` ... ``), state the exact defect in the title with Unicode version inequalities (`≥`, `≤`, `<`) and link the exact regressing `magento/magento2` blob or commit Onebox(es) in Post #1.  
1. Validate every `mage2.pro` draft with `harness.py discourse-article lint` (zero violations) before editing or publishing via `harness.py discourse-article`, and verify live read-back (`/raw/<id>` and `/t/<id>.json`) after publication.  